"""OCR behind one small interface. Engine: PaddleOCR (pretrained, CPU).

Flow: preprocess -> detect+recognize -> drop artifacts -> group into lines (deskewed;
LTR for en, RTL for ar) -> status (ok / no_text / low_quality).
Never edits or "fixes" recognized text. Thresholds were calibrated on SIMULATED
fixtures (docs/testing.md) and must be re-checked on real OV7670 captures.
"""

import math
import re
import os
import statistics
import threading
from dataclasses import dataclass, field
from enum import Enum

import cv2
import numpy as np

# Skip PaddleX's network connectivity check on every model load.
os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")


class OcrLang(str, Enum):
    en = "en"
    ar = "ar"


class OcrStatus(str, Enum):
    ok = "ok"
    no_text = "no_text"  # no readable text found
    low_quality = "low_quality"  # text present but unreliable -> recapture


@dataclass
class OcrLine:
    text: str
    confidence: float  # lowest word confidence in the line
    box: list[int]  # [x1, y1, x2, y2] in input-frame pixels


@dataclass
class OcrResult:
    status: OcrStatus
    text: str  # empty unless status is ok
    lines: list[OcrLine] = field(default_factory=list)
    mean_confidence: float = 0.0
    lang: str = ""  # language model actually used: "en" | "ar"
    detected_lang: str = ""  # auto mode: what language ID decided ("en" | "ar" | "unknown")


@dataclass(frozen=True)
class OcrConfig:
    upscale: float = 2.0  # measured: 160x120 CER 0.32 -> 0.22; neutral at 320x240
    max_side: int = 1280  # never upscale past this (large inputs got ~50x slower)
    clahe: bool = False  # measured: no consistent gain
    min_word_conf: float = 0.5  # drop recognized words below this
    low_quality_conf: float = 0.8  # char-weighted mean confidence below this -> low_quality
    min_text_px: float = 13.0  # any line shorter than this (frame px) -> low_quality
    artifact_max_chars: int = 2  # <= this many chars in a box taller than
    artifact_min_height: float = 1 / 3  # ... this fraction of the frame = edge artifact


def scale_for(image: np.ndarray, cfg: OcrConfig) -> float:
    return max(1.0, min(cfg.upscale, cfg.max_side / max(image.shape[:2])))


def preprocess(image: np.ndarray, cfg: OcrConfig) -> np.ndarray:
    """Return a 3-channel BGR image ready for PaddleOCR."""
    img = image if image.ndim == 3 else cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    s = scale_for(image, cfg)
    if s != 1.0:
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    if cfg.clahe:
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        lab[..., 0] = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(lab[..., 0])
        img = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    return img


@dataclass
class Word:
    text: str
    conf: float
    quad: np.ndarray  # 4x2 corners (tl, tr, br, bl) in frame pixels

    @property
    def height(self) -> float:
        tl, tr, br, bl = self.quad
        return float((np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)) / 2)

    @property
    def angle(self) -> float:
        tl, tr = self.quad[0], self.quad[1]
        return math.atan2(tr[1] - tl[1], tr[0] - tl[0])


def group_lines(words: list[Word], rtl: bool) -> list[list[Word]]:
    """Group words into lines in a deskewed frame (rotate by the median text angle),
    then order lines top-to-bottom and words LTR/RTL."""
    if not words:
        return []
    a = -statistics.median(w.angle for w in words)
    cos, sin = math.cos(a), math.sin(a)

    def rot(w: Word) -> tuple[float, float]:
        cx, cy = w.quad.mean(axis=0)
        return cx * cos - cy * sin, cx * sin + cy * cos

    tol = 0.5 * statistics.median(w.height for w in words)
    lines: list[tuple[float, list[tuple[float, Word]]]] = []  # (mean y, [(x, word)])
    for x, y, w in sorted(((*rot(w), w) for w in words), key=lambda t: t[1]):
        for i, (ly, members) in enumerate(lines):
            if abs(y - ly) <= tol:
                members.append((x, w))
                lines[i] = ((ly * (len(members) - 1) + y) / len(members), members)
                break
        else:
            lines.append((y, [(x, w)]))
    lines.sort(key=lambda t: t[0])
    return [[w for _, w in sorted(m, key=lambda t: t[0], reverse=rtl)] for _, m in lines]


def is_artifact(w: Word, frame_h: int, cfg: OcrConfig) -> bool:
    """Tiny text in a huge box: an object edge read as '1', 'l', '口', etc."""
    return len(w.text) <= cfg.artifact_max_chars and w.height > frame_h * cfg.artifact_min_height


def classify(lines: list[OcrLine], cfg: OcrConfig) -> tuple[OcrStatus, float]:
    if not lines:
        return OcrStatus.no_text, 0.0
    total = sum(len(ln.text) for ln in lines)
    mean = sum(ln.confidence * len(ln.text) for ln in lines) / max(total, 1)
    too_small = any(ln.box[3] - ln.box[1] < cfg.min_text_px for ln in lines)
    if mean < cfg.low_quality_conf or too_small:
        return OcrStatus.low_quality, mean
    return OcrStatus.ok, mean


# A word that starts with a digit and has only digits and the letter o/O ("7o", "1o5"):
# handwritten zeros that OCR read as the letter. Words with other letters ("10oz") stay as-is.
_DIGIT_O = re.compile(r"(?<![^\W\d_])[0-9][0-9oO]*(?![^\W\d_])")


def fix_zeros(text: str) -> str:
    return _DIGIT_O.sub(lambda m: m.group().replace("o", "0").replace("O", "0"), text)


def to_line(ws: list[Word]) -> OcrLine:
    pts = np.vstack([w.quad for w in ws])
    return OcrLine(
        text=fix_zeros(" ".join(w.text for w in ws)),
        confidence=round(min(w.conf for w in ws), 4),
        box=[int(v) for v in (*pts.min(axis=0), *pts.max(axis=0))],
    )


class OcrService:
    """Lazily loads one PaddleOCR pipeline per language. Thread-safe (serialized)."""

    def __init__(self, cfg: OcrConfig | None = None):
        self.cfg = cfg or OcrConfig()
        self._engines: dict[OcrLang, object] = {}
        self._lock = threading.Lock()

    def _engine(self, lang: OcrLang):
        if lang not in self._engines:
            from paddleocr import PaddleOCR  # heavy import, only when OCR is used

            self._engines[lang] = PaddleOCR(
                lang=lang.value,
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
        return self._engines[lang]

    def read(self, image: np.ndarray, lang: OcrLang, cfg: OcrConfig | None = None) -> OcrResult:
        cfg = cfg or self.cfg
        img = preprocess(image, cfg)
        with self._lock:
            res = self._engine(lang).predict(img)[0]

        words = [
            Word(t.strip(), float(c), np.asarray(q, dtype=float) / scale_for(image, cfg))
            for t, c, q in zip(res["rec_texts"], res["rec_scores"], res["rec_polys"])
            if t.strip() and c >= cfg.min_word_conf
        ]
        words = [w for w in words if not is_artifact(w, image.shape[0], cfg)]
        lines = [to_line(ws) for ws in group_lines(words, rtl=lang is OcrLang.ar)]
        status, mean = classify(lines, cfg)
        text = "\n".join(ln.text for ln in lines) if status is OcrStatus.ok else ""
        return OcrResult(status, text, lines, round(mean, 4), lang=lang.value)

    def read_auto(self, image: np.ndarray, cfg: OcrConfig | None = None) -> OcrResult:
        """Language-agnostic read. Measured on fixtures: the Arabic model also reads Latin text,
        the English one can't read Arabic. So: read with Arabic, run language ID on what it
        found, and re-read with the English model (better accuracy + LTR order) if it's English."""
        from app.nlp.lang_id import detect

        first = self.read(image, OcrLang.ar, cfg)
        found = " ".join(ln.text for ln in first.lines)  # also low_quality lines
        lang = "unknown"
        if found:
            d = detect(found)
            # Arabizi is a chat style, not a print style: Latin letters in a picture are read
            # (and spoken) as English. Otherwise "HELLO" got the Arabic voice (real camera test).
            lang = "en" if d.arabizi else d.lang
        if lang == "en":
            result = self.read(image, OcrLang.en, cfg)
        else:
            result = first
        result.detected_lang = lang
        return result
