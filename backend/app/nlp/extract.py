"""Key information extraction from OCR text (EN + AR). Rule-based ON PURPOSE:
every value is an exact span of the OCR text, so numbers can never be altered or invented.

Types: PRICE, TOTAL, PERCENT, DATE, EXPIRY, TIME, PHONE, QUANTITY.
`value` = the same span with ASCII digits (for matching); dates are NOT reinterpreted
(20/01/2027 is not converted, because dd/mm vs mm/dd can't be known from text alone).
"""

import re
from dataclasses import dataclass

from app.nlp.textutil import ascii_digits

NUM = r"\d+(?:[.,٫]\d+)*"
_EN_MONTHS = (
    "january|february|march|april|may|june|july|august|september|october|november|december|"
    "jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec"
)
_AR_MONTHS = "يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر"
_CUR_AFTER = r"egp|l\.?e\.?|usd|eur|sar|aed|pounds?|dollars?|[$€£]|جنيه(?:ا|ات)?|ج\.م\.?|ريال|درهم|دولار"
_CUR_BEFORE = r"[$€£]|egp|usd|sar|aed|eur"
_UNITS = (
    r"ml|l|liters?|litres?|g|gm|grams?|kg|mg|mcg|tablets?|caps(?:ules)?|pcs|pieces|"
    r"مل|لتر|جم|جرام|غرام|غ|كجم|كغ|ملغ|مجم|حبة|حبات|قرص|أقراص"
)
_END = r"(?![\w%٪])"  # not followed by a letter/digit/percent
# Before a number: block Latin letters/digits ("MS985", "x1.5") but ALLOW Arabic letters,
# because Arabic OCR often glues the label to the number ("الحجم٢٥٠ مل", seen on real OCR output).
_START = r"(?<![A-Za-z\d.,])"

PATTERNS: list[tuple[str, re.Pattern]] = [
    # Dates first so their digits aren't reused as prices/times.
    ("DATE", re.compile(rf"\d{{4}}-\d{{1,2}}-\d{{1,2}}{_END}")),
    ("DATE", re.compile(rf"(?<![\d.,])\d{{1,2}}[/.\-]\d{{1,2}}[/.\-]\d{{2,4}}{_END}")),
    ("DATE", re.compile(rf"\d{{1,2}}\s+(?:{_EN_MONTHS}|{_AR_MONTHS})\.?,?\s+\d{{4}}{_END}", re.I)),
    ("DATE", re.compile(rf"(?:{_EN_MONTHS})\.?\s+\d{{1,2}},?\s+\d{{4}}{_END}", re.I)),
    ("MONTH_YEAR", re.compile(rf"(?<![\d.,/])\d{{1,2}}/\d{{4}}{_END}")),  # only kept as EXPIRY
    ("TIME", re.compile(rf"(?<![\d:])\d{{1,2}}:\d{{2}}(?:\s?(?:am|pm|a\.m\.|p\.m\.|ص|م)(?!\w))?(?![\d:])", re.I)),
    ("PHONE", re.compile(r"(?<!\d)(?:\+\d{1,3}[\s-]?)?0\d{2,3}(?:[\s-]?\d{3,4}){2}(?!\d)")),
    ("PERCENT", re.compile(rf"(?:{NUM}\s?[%٪]|[%٪]\s?{NUM}{_END})")),
    # Ranges ("1-2 tablets") are one quantity: a dose range is key info on medicine labels.
    ("QUANTITY", re.compile(rf"{_START}{NUM}(?:\s?[-–]\s?{NUM})?\s?(?:{_UNITS}){_END}|(?<!\w)x\d+{_END}", re.I)),
    ("PRICE", re.compile(rf"(?:{_CUR_BEFORE})\s?{NUM}{_END}", re.I)),
    ("PRICE", re.compile(rf"{_START}{NUM}\s?(?:{_CUR_AFTER})(?!\w)", re.I)),
    ("PRICE", re.compile(rf"(?<![\w.,/:]){{1}}\d+(?:,\d{{3}})*[.,]\d{{2}}{_END}")),  # receipt style 15.00
]

_TOTAL = re.compile(r"\b(?:total|sum|amount due|grand total)\b|المجموع|الإجمالي|الاجمالي|إجمالي|اجمالي", re.I)
_EXPIRY = re.compile(
    r"\b(?:exp(?:iry|ires|iration)?\.?|best before|bb|use by|use before)\b|انتهاء|الانتهاء|صالح حتى|ينتهي|الصلاحية",
    re.I,
)
_PRODUCED = re.compile(r"\b(?:prod(?:uced|uction)?|mfg|mfd|manufactured)\b|إنتاج|الإنتاج|انتاج", re.I)


@dataclass
class Entity:
    type: str
    text: str  # exact span from the OCR text
    value: str  # same span, ASCII digits
    line: int  # 0-based line index


def extract(text: str) -> list[Entity]:
    out: list[Entity] = []
    for li, line in enumerate(text.splitlines()):
        claimed: list[tuple[int, int]] = []
        found: list[tuple[int, Entity]] = []
        expiry_line = bool(_EXPIRY.search(line)) and not _PRODUCED.search(line)
        total_line = bool(_TOTAL.search(line))
        for etype, pat in PATTERNS:
            for m in pat.finditer(line):
                a, b = m.span()
                if any(a < cb and ca < b for ca, cb in claimed):
                    continue
                span = m.group().strip()
                t = etype
                if etype in ("DATE", "MONTH_YEAR"):
                    if expiry_line:
                        t = "EXPIRY"
                    elif etype == "MONTH_YEAR":
                        continue  # "03/2026" alone is too ambiguous (could be a ratio)
                elif etype == "PRICE" and total_line:
                    t = "TOTAL"
                claimed.append((a, b))
                found.append((a, Entity(t, span, ascii_digits(span), li)))
        out.extend(e for _, e in sorted(found, key=lambda x: x[0]))
    return out
