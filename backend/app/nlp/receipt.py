"""Receipt understanding: OCR lines -> labelled words -> table -> EXACT answers.

Sequence labeller: CRF (conditional random field) trained from scratch on CORD-v2 receipts
(CC-BY-4.0; scripts/make_cord_data.py). Labels: ITEM, QTY, UNIT_PRICE, PRICE, SUBTOTAL, TAX,
TOTAL, CASH, CHANGE, O. Then a table (items with qty/price + totals) is built and simple
questions ("cheapest item?", "how many items?", "total?", "price of milk?") are answered by
calculation, so the answer can't be invented. Anything else falls back to the LLM.
"""

import json
import re
import threading
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from app.nlp.textutil import DATA, ascii_digits, normalize

NUMERIC = re.compile(r"^[\-]?[\d.,]*\d[\d.,]*$")
LINE_KEYS = {
    "total": r"\btotal\b|الإجمالي|الاجمالي|المجموع|إجمالي|اجمالي",
    "sub": r"\bsub\s?-?total|subtotal|\bsub\b",
    "tax": r"\btax\b|\bvat\b|service|ضريب|خدمة",
    "cash": r"\bcash\b|\bcard\b|\bdebit\b|\bcredit\b|نقد|بطاقة",
    "change": r"\bchange\b|\bkembali|الباقي|باقي",
    "qty": r"\bqty\b|\bx\s?\d|\d\s?x\b",
}


def tokenize(text: str) -> list[list[str]]:
    return [ln.split() for ln in text.splitlines() if ln.split()]


def _shape(w: str) -> str:
    w = ascii_digits(w)
    s = re.sub(r"[A-Z]", "A", w)
    s = re.sub(r"[a-z]", "a", s)
    s = re.sub(r"\d", "9", s)
    s = re.sub(r"[؀-ۿ]", "ع", s)
    return re.sub(r"(.)\1+", r"\1", s)


def features(lines: list[list[str]]) -> list[dict]:
    feats = []
    n_lines = len(lines)
    for li, toks in enumerate(lines):
        line_text = normalize(" ".join(toks))
        keys = {k for k, pat in LINE_KEYS.items() if re.search(pat, line_text)}
        nums = [i for i, t in enumerate(toks) if NUMERIC.match(ascii_digits(t))]
        for i, tok in enumerate(toks):
            w = ascii_digits(tok)
            f = {
                "bias": 1.0,
                "w": normalize(tok)[:20],
                "shape": _shape(tok),
                "num": bool(NUMERIC.match(w)),
                "dec2": bool(re.search(r"[.,]\d{2}$", w)),
                "thou": bool(re.search(r"\d[.,]\d{3}$", w)),
                "x": w.lower() in ("x", "@") or bool(re.match(r"^x\d+$|^\d+x$", w.lower())),
                "first": i == 0,
                "last": i == len(toks) - 1,
                "last_num": bool(nums) and i == nums[-1],
                "first_num": bool(nums) and i == nums[0],
                "n_nums": min(len(nums), 3),
                "line_pos": round(li / max(n_lines - 1, 1), 1),
                "alpha": bool(re.search(r"[A-Za-z؀-ۿ]", tok)),
            }
            for k in keys:
                f[f"key_{k}"] = True
            for off in (-1, 1):
                j = i + off
                if 0 <= j < len(toks):
                    f[f"{off}:w"] = normalize(toks[j])[:20]
                    f[f"{off}:shape"] = _shape(toks[j])
                else:
                    f[f"{off}:edge"] = True
            feats.append(f)
    return feats


def load_cord(split: str, prefix: str = "cord_") -> list[list[list[tuple[str, str]]]]:
    with open(DATA / f"{prefix}{split}.jsonl", encoding="utf-8") as fh:
        return [[[(w, lab) for w, lab in line] for line in json.loads(r)["lines"]] for r in fh]


def train_crf(receipts, c1: float = 0.3, c2: float = 0.1):  # chosen on CORD dev
    import sklearn_crfsuite

    X = [features([[w for w, _ in line] for line in r]) for r in receipts]
    y = [[lab for line in r for _, lab in line] for r in receipts]
    crf = sklearn_crfsuite.CRF(algorithm="lbfgs", c1=c1, c2=c2, max_iterations=200,
                               all_possible_transitions=True)
    crf.fit(X, y)
    return crf


_crf = None
_lock = threading.Lock()


def get_crf():
    global _crf
    with _lock:
        if _crf is None:
            _crf = train_crf(load_cord("train") + load_cord("veo_receipts_train", prefix=""))
        return _crf


def label(lines: list[list[str]], crf=None) -> list[list[str]]:
    flat = (crf or get_crf()).predict_single(features(lines))
    out, k = [], 0
    for toks in lines:
        out.append(flat[k : k + len(toks)])
        k += len(toks)
    return out


# --- Rule baseline (evaluation only) ---
def baseline(lines: list[list[str]]) -> list[list[str]]:
    out = []
    for toks in lines:
        text = normalize(" ".join(toks))
        nums = [i for i, t in enumerate(toks) if NUMERIC.match(ascii_digits(t))]
        labs = ["O"] * len(toks)
        if nums:
            role = "PRICE"
            for key, lab in (("sub", "SUBTOTAL"), ("total", "TOTAL"), ("tax", "TAX"),
                             ("change", "CHANGE"), ("cash", "CASH")):
                if re.search(LINE_KEYS[key], text):
                    role = lab
                    break
            labs[nums[-1]] = role
            if role == "PRICE":
                for i, t in enumerate(toks):
                    if i != nums[-1]:
                        labs[i] = "QTY" if (i in nums or t.lower() == "x") else "ITEM"
        out.append(labs)
    return out


# --- Table + exact answers ---
def parse_amount(s: str) -> float | None:
    s = ascii_digits(s).replace(" ", "").lstrip("-")
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):  # 75,000 / 60.000 thousands
        return float(re.sub(r"[.,]", "", s))
    s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


@dataclass
class Row:
    item: str
    qty: str
    price: str  # exact text from OCR


@dataclass
class Table:
    rows: list[Row] = field(default_factory=list)
    totals: dict[str, str] = field(default_factory=dict)  # SUBTOTAL/TAX/TOTAL/CASH/CHANGE -> text

    def verified(self) -> bool:
        """Receipt self-check: item prices add up to the printed SUBTOTAL or TOTAL.
        If a row was missed or a price misread, the sum won't match, so we don't trust it."""
        prices = [parse_amount(r.price) for r in self.rows]
        if not prices or None in prices:
            return False
        s = sum(prices)
        for key in ("SUBTOTAL", "TOTAL"):
            v = parse_amount(self.totals.get(key, ""))
            if v is not None and abs(s - v) <= 0.011:
                return True
        return False


def build_table(lines: list[list[str]], labels: list[list[str]]) -> Table:
    t = Table()
    for toks, labs in zip(lines, labels):
        item = " ".join(w for w, lab in zip(toks, labs) if lab == "ITEM")
        price = [w for w, lab in zip(toks, labs) if lab == "PRICE"]
        qty = " ".join(w for w, lab in zip(toks, labs) if lab == "QTY")
        if item and price:
            t.rows.append(Row(item, qty, price[-1]))
        elif item and t.rows and not t.rows[-1].item.endswith(item) and not price and not qty:
            t.rows[-1].item += " " + item  # item name wrapped onto the next line
        for w, lab in zip(toks, labs):
            if lab in ("SUBTOTAL", "TAX", "TOTAL", "CASH", "CHANGE"):
                t.totals[lab] = w
    return t


def table_from_text(text: str) -> Table:
    lines = tokenize(text)
    return build_table(lines, label(lines)) if lines else Table()


_Q = {
    "cheapest": r"cheapest|least expensive|lowest price|ارخص|أرخص|الأرخص|الارخص",
    "priciest": r"most expensive|priciest|highest price|اغلى|أغلى|الأغلى|الاغلى",
    "count": r"how many (?:items|things|products)|number of items|كام صنف|كم صنف|عدد الاصناف|عدد الأصناف",
    "total": r"\btotal\b|how much (?:did i|in total)|الإجمالي|الاجمالي|المجموع|دفعت كام|كم دفعت",
}
_PRICE_OF = re.compile(r"(?:price of|how much (?:is|was|were|are) (?:the )?|cost of)\s*(.+?)\??$|"
                       r"(?:سعر|بكام|بكم)\s+(.+?)[؟?]?$", re.I)


@dataclass
class TableAnswer:
    answer: str
    op: str


def answer_question(question: str, table: Table, lang: str) -> TableAnswer | None:
    """Exact answer from a VERIFIED table, or None (caller falls back to the LLM)."""
    if not table.verified():
        return None
    q = normalize(question)
    priced = [(r, parse_amount(r.price)) for r in table.rows]
    priced = [(r, v) for r, v in priced if v is not None]

    def say(en: str, ar: str, op: str) -> TableAnswer:
        return TableAnswer(ar if lang == "ar" else en, op)

    if re.search(_Q["cheapest"], q) and priced:
        r, _ = min(priced, key=lambda rv: rv[1])
        return say(f"The cheapest item is {r.item} at {r.price}.", f"أرخص صنف هو {r.item} بسعر {r.price}.", "cheapest")
    if re.search(_Q["priciest"], q) and priced:
        r, _ = max(priced, key=lambda rv: rv[1])
        return say(f"The most expensive item is {r.item} at {r.price}.", f"أغلى صنف هو {r.item} بسعر {r.price}.", "priciest")
    if re.search(_Q["count"], q) and table.rows:
        n = len(table.rows)
        return say(f"There are {n} items.", f"يوجد {n} أصناف.", "count")
    if re.search(_Q["total"], q) and "TOTAL" in table.totals:
        v = table.totals["TOTAL"]
        return say(f"The total is {v}.", f"الإجمالي {v}.", "total")
    m = _PRICE_OF.search(q)
    if m and table.rows:
        target = (m.group(1) or m.group(2) or "").strip()
        best = max(table.rows, key=lambda r: SequenceMatcher(None, normalize(r.item), target).ratio())
        if SequenceMatcher(None, normalize(best.item), target).ratio() >= 0.6:
            return say(f"{best.item} costs {best.price}.", f"سعر {best.item} هو {best.price}.", "price_of")
    return None
