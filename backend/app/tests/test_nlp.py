"""VEO's NLP components: behaviour checks + regression guards on the held-out test sets.
Guards are set a little below the scores reported in docs/testing.md."""

import json

import pytest

from app.nlp import doctype, extract, faithfulness, intent, lang_id
from app.nlp.textutil import DATA, load_tsv

# ---------- language ID ----------


@pytest.mark.parametrize(
    "text,lang,arabizi",
    [
        ("how much is the milk", "en", False),
        ("السعر كام", "ar", False),
        ("el se3r kam", "ar", True),
        ("ana mesh fahem", "ar", True),  # Arabizi without digits
        ("call 0123 456 789", "en", False),  # standalone numbers are masked
        ("15.00", "unknown", False),
    ],
)
def test_lang_id(text, lang, arabizi):
    r = lang_id.detect(text)
    assert (r.lang, r.arabizi) == (lang, arabizi)


def test_lang_id_final_test_set_guard():
    rows = load_tsv("langid_test_final.tsv")
    acc = sum(lang_id.label_of(lang_id.detect(t)) == g for g, t in rows) / len(rows)
    assert acc >= 0.95


# ---------- intent ----------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("read this", "capture"),
        ("اقرأ ده", "capture"),
        ("read it again", "read"),
        ("how much is the milk", "question"),
        ("translate it", "translate"),
        ("كفاية", "stop"),
        ("say that again", "repeat"),
    ],
)
def test_intent(text, expected):
    assert intent.classify(text).intent == expected


def test_intent_test_set_guard():
    rows = load_tsv("intent_test.tsv")
    preds = [intent.classify(t).intent for _, t in rows]
    wrong = sum(p != g and p != "unclear" for (g, _), p in zip(rows, preds))
    assert wrong <= 6  # measured: 5 wrong actions out of 59 (3 before the out-of-scope class)


def test_intent_final_test_set_guard():
    rows = load_tsv("intent_test_final.tsv")
    preds = [intent.classify(t).intent for _, t in rows]
    assert sum(p != g and p != "unclear" for (g, _), p in zip(rows, preds)) <= 3  # measured 2/40


@pytest.mark.parametrize("text", ["set an alarm for seven am", "what's the weather tomorrow", "شغل أغنية"])
def test_out_of_scope_never_triggers_an_action(text):
    # Safe outcomes: "out of scope" reply, or asking back. Never a reading action.
    assert intent.classify(text).intent in ("out_of_scope", "unclear")


def test_alarm_is_out_of_scope():
    assert intent.classify("set an alarm for seven am").intent == "out_of_scope"


def test_out_of_scope_massive_test_guard():
    rows = load_tsv("oos_test.tsv")
    preds = [intent.classify(t).intent for _, t in rows]
    wrong = sum(p not in ("out_of_scope", "unclear") for p in preds)
    assert wrong <= 40  # measured 25/1000 (307/1000 before)


# ---------- key information extraction ----------


def test_extract_receipt_exact_spans():
    ents = extract.extract("CITY MARKET\nBread 15.00\nTOTAL 132.50 EGP")
    assert [(e.type, e.text) for e in ents] == [("PRICE", "15.00"), ("TOTAL", "132.50 EGP")]


def test_extract_never_rewrites_digits():
    (e,) = extract.extract("فول ١٥ جنيه")
    assert e.text == "١٥ جنيه"  # Arabic-Indic digits kept as written
    assert e.value == "15 جنيه"  # ASCII only in the matching value


def test_extract_expiry_vs_production():
    ents = extract.extract("Produced: 10/02/2026\nExpires: 10/02/2028")
    assert [(e.type, e.text) for e in ents] == [("DATE", "10/02/2026"), ("EXPIRY", "10/02/2028")]


def test_extract_test_set_guard():
    from collections import Counter

    tp = fp = fn = 0
    for line in open(DATA / "extract_test.jsonl", encoding="utf-8"):
        d = json.loads(line)
        gold = Counter(map(tuple, d["entities"]))
        pred = Counter((e.type, e.text) for e in extract.extract(d["text"]))
        hit = sum((gold & pred).values())
        tp, fp, fn = tp + hit, fp + sum(pred.values()) - hit, fn + sum(gold.values()) - hit
    f1 = 2 * tp / (2 * tp + fp + fn)
    assert f1 >= 0.95


# ---------- document type ----------


@pytest.mark.parametrize(
    "text,label",
    [
        ("SUPER SAVE\nBread 15.00\nTOTAL 32.50 EGP", "receipt"),
        ("Paracetamol 500 mg\nTake 1 tablet every 6 hours", "medicine"),
        ("مخرج الطوارئ\nممنوع الوقوف أمام الباب", "sign"),
    ],
)
def test_doctype(text, label):
    assert doctype.classify(text).label == label


def test_doctype_empty_is_unknown():
    assert doctype.classify("   ").label == "unknown"


def test_doctype_test_set_guard():
    rows = doctype.load_rows("doctype_test.tsv")
    acc = sum(doctype.classify(t).label == g for g, t in rows) / len(rows)
    assert acc >= 0.70  # measured 0.738


# ---------- hallucination check (real multilingual NLI model) ----------

SRC = "CITY MARKET\nBread 15.00\nMilk 1L 32.50\nTOTAL 47.50 EGP"


def test_faithful_answer_passes():
    assert faithfulness.check(SRC, "The milk was 32.50 EGP.").supported


def test_wrong_number_is_caught_by_number_check():
    f = faithfulness.check(SRC, "The milk was 35.50 EGP.")
    assert not f.supported and f.sentences[0].missing_numbers == ["35"]


def test_invented_fact_is_caught_by_nli():
    assert not faithfulness.check(SRC, "You paid by credit card.").supported


def test_disclaimers_are_not_checked():
    f = faithfulness.check(SRC, "The milk was 32.50 EGP. This is not financial advice.")
    assert f.supported and len(f.sentences) == 1


def test_faith_test_set_guard():
    docs = [json.loads(line) for line in open(DATA / "faith_test.jsonl", encoding="utf-8")]
    caught = sum(
        not faithfulness.check(d["source"], d["answer"]).supported
        for d in docs if d["label"] == "unsupported"
    )
    assert caught >= 17  # measured: 18/18


# ---------- receipt understanding (CRF on CORD-v2 + VEO receipts) ----------

from app.nlp import receipt  # noqa: E402

RECEIPT = "CITY MARKET\nBread 15.00\nMilk 1L 32.50\nEggs x12 85.00\nTOTAL 132.50 EGP"


def test_receipt_table_is_verified_and_exact():
    t = receipt.table_from_text(RECEIPT)
    assert t.verified() and [r.price for r in t.rows] == ["15.00", "32.50", "85.00"]
    assert "Bread" in receipt.answer_question("what's the cheapest item?", t, "en").answer
    assert "3" in receipt.answer_question("how many items?", t, "en").answer


def test_receipt_misread_price_is_not_trusted():
    t = receipt.table_from_text("SHOP\nChips 15.00\nJuice 22.00\nChocolate 3O.00\nTOTAL 67.00")
    assert not t.verified()
    assert receipt.answer_question("what's the cheapest", t, "en") is None  # -> LLM instead


def test_arabic_receipt():
    t = receipt.table_from_text("محل الأمانة\nسكر ٥٠\nزيت ٩٠\nأرز ٤٢\nالإجمالي ١٨٢ جنيه")
    a = receipt.answer_question("إيه أرخص حاجة؟", t, "ar")
    assert t.verified() and a is not None and "٤٢" in a.answer


def test_receipt_cord_test_guard():
    from sklearn_crfsuite import metrics

    labs = ["ITEM", "QTY", "UNIT_PRICE", "PRICE", "SUBTOTAL", "TAX", "TOTAL", "CASH", "CHANGE"]
    test = receipt.load_cord("test")
    gold = [[lab for line in r for _, lab in line] for r in test]
    pred = [[lab for row in receipt.label([[w for w, _ in ln] for ln in r]) for lab in row] for r in test]
    assert metrics.flat_f1_score(gold, pred, average="micro", labels=labs) >= 0.92  # measured 0.941


# ---------- offline extractive QA (pretrained, used as-is) ----------

from app.nlp import extractive_qa  # noqa: E402


def test_extractive_qa_quotes_exact_span():
    ctx = "Platform 4\nTrain to Alexandria\nDeparts 10:45"
    span = extractive_qa.answer("What time does the train leave?", ctx)
    assert span.text == "10:45" and ctx[span.start:span.end] == "10:45"


def test_extractive_qa_abstains_when_not_in_text():
    assert extractive_qa.answer("How much is a ticket?", "Platform 4\nTrain to Alexandria").text == ""
