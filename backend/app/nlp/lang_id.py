"""Language identification for VEO: Arabic, English, or Arabizi (Arabic in Latin letters).

Two stages:
1. Script rule: share of Arabic vs Latin letters. Arabic script -> "ar".
2. Latin text -> trained character n-gram classifier: English vs Arabizi ("el se3r kam").
   Arabizi is Arabic, so VEO answers it in Arabic.
"""

import re
import threading
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline

from app.nlp.textutil import ARABIC_LETTER, LATIN_LETTER, load_tsv, normalize  # noqa: F401

MIN_LETTERS = 2

# Standalone numbers ("0123", "12.50", "20/01") carry no language signal; Arabizi digits sit
# INSIDE words as letters ("se3r", "7abaya"). Mask the standalone ones so the model can't
# learn "digits = Arabizi". (Change made after error analysis on langid_test_hard.tsv.)
_STANDALONE_NUM = re.compile(r"(?<![a-z])\d[\d.,:/-]*(?![a-z])")


def features_text(text: str) -> str:
    return _STANDALONE_NUM.sub(" # ", normalize(text))


@dataclass
class LangResult:
    lang: str  # "en" | "ar" | "unknown"
    confidence: float
    arabic_ratio: float  # Arabic letters / all letters
    arabizi: bool = False  # Arabic written in Latin letters


def build_latin_model(rows: list[tuple[str, str]]) -> Pipeline:
    """English vs Arabizi on Latin-script rows. Char n-grams catch '3', '7', '2' as letters, 'el ', 'kh'."""
    rows = [(lab, txt) for lab, txt in rows if lab in ("en", "ar_latn")]
    model = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 4), sublinear_tf=True),
        LogisticRegression(C=10, max_iter=2000, random_state=0),
    )
    model.fit([features_text(t) for _, t in rows], [lab for lab, _ in rows])
    return model


_model: Pipeline | None = None
_lock = threading.Lock()


def _latin_model() -> Pipeline:
    global _model
    with _lock:
        if _model is None:
            _model = build_latin_model(load_tsv("langid_train.tsv"))
        return _model


def detect(text: str, latin_model: Pipeline | None = None) -> LangResult:
    ar = len(ARABIC_LETTER.findall(text))
    la = len(LATIN_LETTER.findall(text))
    total = ar + la
    if total < MIN_LETTERS:
        return LangResult("unknown", 0.0, 0.0)
    ratio = ar / total
    if ratio >= 0.5:
        return LangResult("ar", round(ratio, 3), round(ratio, 3))
    model = latin_model or _latin_model()
    probs = dict(zip(model.classes_, model.predict_proba([features_text(text)])[0]))
    if probs["ar_latn"] > probs["en"]:
        return LangResult("ar", round(float(probs["ar_latn"]), 3), round(ratio, 3), arabizi=True)
    return LangResult("en", round(float(probs["en"]), 3), round(ratio, 3))


def label_of(r: LangResult) -> str:
    """Fine-grained label used in evaluation: en | ar | ar_latn | unknown."""
    return "ar_latn" if r.arabizi else r.lang
