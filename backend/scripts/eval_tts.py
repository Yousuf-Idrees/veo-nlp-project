"""TTS intelligibility: text -> WAV (as served) -> Whisper -> text -> CER.

Usage (from backend/):
  pip install -r requirements-dev.txt
  python -m scripts.eval_tts [--engine edge|piper] [--rate 16000] [--channels 1]

--engine edge: online Microsoft voices (needs internet). A phrase where the online voice
failed and Piper spoke instead is retried, then reported as FALLBACK and left out of the mean.

Whisper ("small", downloaded once ~500 MB) is a stand-in listener: a low CER means the
speech is understandable to a strong ASR model. It is NOT a human listening test.
"""

import argparse
import io
import re
import time
import unicodedata
import wave

import numpy as np
import soxr

from app.core.config import Settings
from app.services.tts_service import TtsService

# (lang, text spoken, [acceptable transcripts]). Texts are real VEO outputs:
# OCR read-outs of fixtures and Gemini answers from docs/testing.md (Phase 3).
# Alternatives cover numbers that Whisper may write as digits or words.
CASES = [
    ("en", "EMERGENCY EXIT\nKeep this door clear\nat all times",
     ["emergency exit keep this door clear at all times"]),
    ("en", "The 1 liter of milk was 32.50 EGP.",
     ["the 1 liter of milk was 32.50 egp", "the one liter of milk was 32.50 egp"]),
    ("en", "The orange juice expires on 20/01/2027.",
     ["the orange juice expires on 20/01/2027", "the orange juice expires on 20 01 2027"]),
    ("en", "100% Natural - No Sugar Added",
     ["100 natural no sugar added", "100 percent natural no sugar added"]),
    ("en", "The text does not mention the price of the door.",
     ["the text does not mention the price of the door"]),
    ("en", "Chapter 3: The River\nThe morning was quiet when Sara reached the old bridge.",
     ["chapter 3 the river the morning was quiet when sara reached the old bridge"]),
    ("ar", "مخرج الطوارئ\nممنوع الوقوف أمام الباب",
     ["مخرج الطوارئ ممنوع الوقوف امام الباب"]),
    ("ar", "سعر الفول ١٥ جنيه.",
     ["سعر الفول 15 جنيه", "سعر الفول خمسه عشر جنيه"]),
    ("ar", "الفصل الأول: البداية\nخرج أحمد من البيت في الصباح الباكر",
     ["الفصل الاول البدايه خرج احمد من البيت في الصباح الباكر"]),
    ("ar", "عصير مانجو طبيعي",
     ["عصير مانجو طبيعي"]),
    ("ar", "خصم ٢٠٪ على كل المنتجات",
     ["خصم 20 بالمئه علي كل المنتجات", "خصم عشرين بالمئه علي كل المنتجات",
      "خصم 20 علي كل المنتجات"]),
    ("ar", "لم أجد نصًا مقروءًا. إذا كان هناك نص، اقترب وحاول مرة أخرى.",
     ["لم اجد نصا مقروءا اذا كان هناك نص اقترب وحاول مره اخري"]),
]

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def norm(s: str) -> str:
    """Lowercase, drop punctuation/diacritics, unify common Arabic letter variants."""
    s = unicodedata.normalize("NFKC", s).lower().translate(_DIGITS)
    s = "".join(c for c in s if not unicodedata.category(c).startswith("M"))  # tashkeel
    s = re.sub("[أإآ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"[^\w\s./]", " ", s)
    s = re.sub(r"(?<!\d)[./]|[./](?!\d)", " ", s)  # keep 32.50 and 20/01, drop sentence dots
    return " ".join(s.split())


def cer(ref: str, hyp: str) -> float:
    prev = list(range(len(hyp) + 1))
    for i, rc in enumerate(ref, 1):
        cur = [i]
        for j, hc in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rc != hc)))
        prev = cur
    return prev[-1] / max(len(ref), 1)


def wav_to_16k_float(data: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(data)) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        ch, rate = w.getnchannels(), w.getframerate()
    if ch == 2:
        pcm = pcm.reshape(-1, 2).mean(axis=1)
    return soxr.resample(pcm, rate, 16000) if rate != 16000 else pcm


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=int, default=16000)
    ap.add_argument("--channels", type=int, default=1)
    ap.add_argument("--whisper", default="small")
    ap.add_argument("--engine", choices=["edge", "piper"], default="piper")
    args = ap.parse_args()

    from faster_whisper import WhisperModel

    s = Settings()
    online = {"en": s.tts_en_edge_voice, "ar": s.tts_ar_edge_voice} if args.engine == "edge" else {}
    tts = TtsService(s.tts_voice_dir, {"en": s.tts_voice_en, "ar": s.tts_voice_ar}, 3000,
                     online=online, online_timeout_s=s.tts_online_timeout_s)
    asr = WhisperModel(args.whisper, device="cpu", compute_type="int8")

    scores = {"en": [], "ar": []}
    for lang, text, refs in CASES:
        for _ in range(3):  # edge-tts sometimes drops a connection: retry before giving up
            tts._last = None  # no repeat-cache hit
            t = time.time()
            data = tts.wav(text, lang, args.rate, args.channels)
            synth_s = time.time() - t
            if not online or tts.last_engine.startswith("edge:"):
                break
        if online and not tts.last_engine.startswith("edge:"):
            print(f"[{lang}] FALLBACK to {tts.last_engine}, not scored: {' '.join(text.split())}")
            continue
        segs, _ = asr.transcribe(wav_to_16k_float(data), language=lang, beam_size=5)
        heard = "".join(x.text for x in segs).strip()
        score = min(cer(norm(r), norm(heard)) for r in refs)
        scores[lang].append(score)
        print(f"[{lang}] {tts.last_engine} CER={score:.3f} synth={synth_s:.2f}s bytes={len(data)}\n"
              f"   said:  {' '.join(text.split())}\n   heard: {heard}", flush=True)
    for lang, v in scores.items():
        if v:
            print(f"{lang}: mean CER {sum(v) / len(v):.3f}, max {max(v):.3f} over {len(v)} phrases")


if __name__ == "__main__":
    main()
