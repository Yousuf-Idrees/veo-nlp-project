"""Shared text helpers. Normalization is for MATCHING/FEATURES only; never shown to users."""

import csv
import re
import unicodedata
from pathlib import Path

DATA = Path(__file__).parent / "data"

ARABIC_LETTER = re.compile(r"[ء-يٮ-ۓۺ-ۿ]")
LATIN_LETTER = re.compile(r"[A-Za-z]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def ascii_digits(s: str) -> str:
    return s.translate(_DIGITS)


def normalize(s: str) -> str:
    """Lowercase, ASCII digits, no Arabic diacritics/tatweel, unified alef/ya/ta-marbuta."""
    s = unicodedata.normalize("NFKC", s).lower().translate(_DIGITS)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").replace("ـ", "")
    s = re.sub("[أإآ]", "ا", s).replace("ى", "ي").replace("ة", "ه")
    return " ".join(s.split())


def load_tsv(name: str) -> list[tuple[str, str]]:
    """(label, text) rows from app/nlp/data/<name>. Header row: label<TAB>text."""
    with open(DATA / name, encoding="utf-8") as f:
        return [(r["label"], r["text"]) for r in csv.DictReader(f, delimiter="\t")]
