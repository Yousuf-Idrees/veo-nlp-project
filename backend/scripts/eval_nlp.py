"""Evaluate VEO's NLP components on their HELD-OUT test sets (never used for training).

Usage (from backend/):  python -m scripts.eval_nlp [langid|intent|extract|doctype|faith|all]
"""

import sys

from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from app.nlp.textutil import load_tsv


def report(name: str, gold: list[str], pred: list[str], baseline: list[str] | None = None) -> dict:
    labels = sorted(set(gold) | set(pred))
    acc = accuracy_score(gold, pred)
    f1 = f1_score(gold, pred, average="macro", zero_division=0)
    print(f"\n=== {name}: n={len(gold)}  accuracy={acc:.3f}  macro-F1={f1:.3f}")
    if baseline is not None:
        print(f"    baseline: accuracy={accuracy_score(gold, baseline):.3f}  "
              f"macro-F1={f1_score(gold, baseline, average='macro', zero_division=0):.3f}")
    print(classification_report(gold, pred, labels=labels, zero_division=0, digits=3))
    print("confusion (rows = gold, cols = predicted):", labels)
    for lab, row in zip(labels, confusion_matrix(gold, pred, labels=labels)):
        print(f"  {lab:>14} {[int(v) for v in row]}")
    return {"accuracy": acc, "macro_f1": f1}


def errors(rows, pred, limit=15):
    bad = [(g, p, t) for (g, t), p in zip(rows, pred) if g != p]
    for g, p, t in bad[:limit]:
        print(f"  ✗ gold={g:<12} pred={p:<12} {t}")
    if len(bad) > limit:
        print(f"  … {len(bad) - limit} more")


def eval_langid():
    from app.nlp import lang_id

    rows = load_tsv("langid_test.tsv")
    pred = [lang_id.label_of(lang_id.detect(t)) for _, t in rows]
    # Baseline: script rule only (any Latin text = English).
    base = ["ar" if lang_id.ARABIC_LETTER.search(t) else "en" for _, t in rows]
    report("Language ID (en / ar / ar_latn=Arabizi)", [g for g, _ in rows], pred, base)
    errors(rows, pred)
    hard = load_tsv("langid_test_hard.tsv")
    pred_h = [lang_id.label_of(lang_id.detect(t)) for _, t in hard]
    base_h = ["ar" if lang_id.ARABIC_LETTER.search(t) else "en" for _, t in hard]
    report("Language ID DEV set (hard cases; used once for error analysis)",
           [g for g, _ in hard], pred_h, base_h)
    errors(hard, pred_h)
    final = load_tsv("langid_test_final.tsv")
    pred_f = [lang_id.label_of(lang_id.detect(t)) for _, t in final]
    base_f = ["ar" if lang_id.ARABIC_LETTER.search(t) else "en" for _, t in final]
    report("Language ID FINAL test (written after all changes, evaluated once)",
           [g for g, _ in final], pred_f, base_f)
    errors(final, pred_f)


def eval_intent():
    from app.nlp import intent

    rows = load_tsv("intent_test.tsv")
    gold = [g for g, _ in rows]
    results = [intent.classify(t) for _, t in rows]
    pred = [r.intent for r in results]
    base = [intent.baseline(t) for _, t in rows]
    report("Intent (8 classes, EN/AR/Arabizi)", gold, pred, base)
    errors(rows, pred)
    wrong_m = sum(p != g and p != "unclear" for g, p in zip(gold, pred))
    asked_m = sum(p == "unclear" for p in pred)
    wrong_b = sum(p != g for g, p in zip(gold, base))
    print(f"  WRONG ACTIONS (did the wrong thing): model {wrong_m}/{len(gold)} "
          f"(asked instead: {asked_m}) vs keyword rules {wrong_b}/{len(gold)} (rules never ask)")
    # Accuracy vs. coverage at different "ask instead of guess" thresholds.
    raw = [r.top[0][0] for r in results]
    conf = [r.top[0][1] for r in results]
    print("  threshold  answered  accuracy-on-answered")
    for th in (0.0, 0.3, 0.4, 0.5, 0.6):
        kept = [(g, p) for g, p, c in zip(gold, raw, conf) if c >= th]
        acc = sum(g == p for g, p in kept) / max(len(kept), 1)
        print(f"  {th:9.2f}  {len(kept):3d}/{len(gold)}   {acc:.3f}")


def _prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def _eval_extract_file(name: str):
    import json
    from collections import Counter

    from app.nlp.extract import extract

    from app.nlp.textutil import DATA

    tp, fp, fn = Counter(), Counter(), Counter()
    misses = []
    with open(DATA / name, encoding="utf-8") as f:
        docs = [json.loads(line) for line in f if line.strip()]
    for d in docs:
        gold = Counter((t, s) for t, s in d["entities"])
        pred = Counter((e.type, e.text) for e in extract(d["text"]))
        for k in gold | pred:
            hit = min(gold[k], pred[k])
            tp[k[0]] += hit
            fp[k[0]] += pred[k] - hit
            fn[k[0]] += gold[k] - hit
            if pred[k] > hit:
                misses.append(f"  ✗ extra   {k[0]:<8} {k[1]!r}")
            if gold[k] > hit:
                misses.append(f"  ✗ missed  {k[0]:<8} {k[1]!r}")
    print(f"\n=== Key information extraction: {name} ({len(docs)} texts, exact span + type match)")
    print(f"  {'type':<9} {'P':>6} {'R':>6} {'F1':>6}  support")
    for t in sorted(set(tp) | set(fp) | set(fn)):
        p, r, f1 = _prf(tp[t], fp[t], fn[t])
        print(f"  {t:<9} {p:6.3f} {r:6.3f} {f1:6.3f}  {tp[t] + fn[t]}")
    p, r, f1 = _prf(sum(tp.values()), sum(fp.values()), sum(fn.values()))
    print(f"  {'MICRO':<9} {p:6.3f} {r:6.3f} {f1:6.3f}  {sum(tp.values()) + sum(fn.values())}")
    print("\n".join(misses[:20]))


def eval_extract():
    _eval_extract_file("extract_dev.jsonl")
    _eval_extract_file("extract_test.jsonl")


def eval_doctype():
    from app.nlp import doctype

    for name, title in [
        ("doctype_dev.tsv", "Document type DEV (first test set; seen, used to diagnose)"),
        ("doctype_test.tsv", "Document type TEST (fresh, written after all changes, evaluated once)"),
    ]:
        rows = doctype.load_rows(name)
        gold = [g for g, _ in rows]
        pred = [doctype.classify(t).label for _, t in rows]
        base = [doctype.baseline(t) for _, t in rows]
        report(title, gold, pred, base)
        errors([(g, t.replace(chr(10), " | ")) for g, t in rows], pred)


def eval_faith():
    import json

    from app.nlp import faithfulness as F
    from app.nlp.textutil import DATA

    for name in ("faith_dev.jsonl", "faith_test.jsonl"):
        docs = [json.loads(line) for line in open(DATA / name, encoding="utf-8") if line.strip()]
        gold = ["unsupported" if d["label"] == "unsupported" else "supported" for d in docs]
        variants = {
            "numbers only (no model)": dict(use_nli=False),
            "NLI only": dict(use_numbers=False),
            "NLI + numbers (VEO)": {},
        }
        print(f"\n=== Hallucination check: {name} ({len(docs)} answers, {gold.count('unsupported')} hallucinated)")
        for vname, kw in variants.items():
            pred = ["supported" if F.check(d["source"], d["answer"], **kw).supported else "unsupported" for d in docs]
            caught = sum(p == g == "unsupported" for p, g in zip(pred, gold))
            alarms = sum(p == "unsupported" and g == "supported" for p, g in zip(pred, gold))
            acc = sum(p == g for p, g in zip(pred, gold)) / len(gold)
            print(f"  {vname:<24} acc={acc:.3f}  caught {caught}/{gold.count('unsupported')}  "
                  f"false alarms {alarms}/{gold.count('supported')}")
            if vname.endswith("(VEO)"):
                for d, p, g in zip(docs, pred, gold):
                    if p != g:
                        print(f"    ✗ gold={g} kind={d['kind']}: {d['answer']}")


def eval_oos():
    from collections import Counter

    from app.nlp import intent

    baseline_model = intent.build_model(load_tsv("intent_train.tsv"))  # no out-of-scope class
    oos = load_tsv("oos_test.tsv")
    for name, mdl in (("before (no OOS class)", baseline_model), ("VEO with OOS (MASSIVE)", None)):
        c = Counter(intent.classify(t, mdl).intent for _, t in oos)
        wrong = len(oos) - c["out_of_scope"] - c["unclear"]
        print(f"\n=== Out-of-scope, MASSIVE test ({len(oos)} real requests, en+ar): {name}")
        print(f"  rejected as out-of-scope {c['out_of_scope']}  asked back {c['unclear']}  WRONG ACTION {wrong}")
    for fname in ("intent_test.tsv", "intent_test_final.tsv"):
        rows = load_tsv(fname)
        for name, mdl in (("before", baseline_model), ("with OOS", None)):
            pred = [intent.classify(t, mdl).intent for _, t in rows]
            wrong = sum(p != g and p != "unclear" for (g, _), p in zip(rows, pred))
            fo = sum(p == "out_of_scope" for p in pred)
            acc = sum(p == g for (g, _), p in zip(rows, pred)) / len(rows)
            print(f"  VEO commands {fname:<22} {name:<9} acc={acc:.3f} wrong actions={wrong:2d} "
                  f"(wrongly out-of-scope {fo}) asked={pred.count('unclear')}  n={len(rows)}")


def _qa_toks(s):
    import collections  # noqa: F401
    import re

    from app.nlp.textutil import normalize

    s = re.sub(r"[^\w\s]", " ", normalize(s))
    return [t[2:] if t.startswith("ال") and len(t) > 3 else t for t in s.split()]  # drop Arabic "al-"


def qa_f1(pred, gold):
    from collections import Counter

    a, b = _qa_toks(pred), _qa_toks(gold)
    if not a or not b:
        return float(a == b)
    c = sum((Counter(a) & Counter(b)).values())
    if c == 0:
        return 0.0
    p, r = c / len(a), c / len(b)
    return 2 * p * r / (p + r)


def qa_em(pred, gold):
    return float(_qa_toks(pred) == _qa_toks(gold))


def _arcd(split):
    import pyarrow.parquet as pq
    from huggingface_hub import HfFileSystem

    path = f"datasets/hsseinmz/arcd@~parquet/plain_text/{split}/0000.parquet"
    return pq.read_table(HfFileSystem().open(path)).to_pylist()


def eval_qa():
    import json

    from app.nlp import extractive_qa as Q
    from app.nlp.textutil import DATA

    m = Q.get_model()
    test = _arcd("validation")
    preds = [Q.answer(r["question"], r["context"], m) for r in test]
    em = sum(max(qa_em(p.text, g) for g in r["answers"]["text"]) for p, r in zip(preds, test)) / len(test)
    f1 = sum(max(qa_f1(p.text, g) for g in r["answers"]["text"]) for p, r in zip(preds, test)) / len(test)
    print(f"\n=== Extractive QA ({Q.MODEL_NAME}, used as-is): ARCD validation = TEST ({len(test)} Arabic questions)")
    print(f"  EM={em:.3f}  F1={f1:.3f}  said 'not in text'={sum(not p.text for p in preds)}")
    docs = [json.loads(line) for line in open(DATA / "qa_veo_test.jsonl", encoding="utf-8")]
    ans = [d for d in docs if d["answers"]]
    una = [d for d in docs if not d["answers"]]
    pa = [Q.answer(d["question"], d["context"], m) for d in ans]
    pu = [Q.answer(d["question"], d["context"], m) for d in una]
    print(f"  VEO texts, answerable ({len(ans)}): EM={sum(max(qa_em(p.text, g) for g in d['answers']) for p, d in zip(pa, ans)) / len(ans):.3f} "
          f"F1={sum(max(qa_f1(p.text, g) for g in d['answers']) for p, d in zip(pa, ans)) / len(ans):.3f}")
    print(f"  VEO texts, NOT answerable ({len(una)}): correctly said 'not in text' {sum(not p.text for p in pu)}/{len(una)}")
    for p, d in zip(pa + pu, ans + una):
        ok = (not d["answers"] and not p.text) or (d["answers"] and max(qa_f1(p.text, g) for g in d["answers"]) >= 0.5)
        if not ok:
            print(f"    ✗ {d['question']} -> {p.text!r} (score {p.score:.2f}; want {d['answers'] or 'no answer'})")


def eval_receipt():
    import json

    from sklearn_crfsuite import metrics

    from app.nlp import receipt as R
    from app.nlp.textutil import DATA, normalize

    labs = ["ITEM", "QTY", "UNIT_PRICE", "PRICE", "SUBTOTAL", "TAX", "TOTAL", "CASH", "CHANGE"]
    crf = R.get_crf()
    test = R.load_cord("test")
    gold = [[lab for line in r for _, lab in line] for r in test]
    toks = [[[w for w, _ in line] for line in r] for r in test]
    pred = [[lab for row in R.label(t, crf) for lab in row] for t in toks]
    base = [[lab for row in R.baseline(t) for lab in row] for t in toks]
    print(f"\n=== Receipt labelling: CORD-v2 test ({len(test)} real receipts, {sum(map(len, gold))} words)")
    print(f"  CRF micro-F1={metrics.flat_f1_score(gold, pred, average='micro', labels=labs):.3f}   "
          f"rule baseline micro-F1={metrics.flat_f1_score(gold, base, average='micro', labels=labs):.3f}")
    print(metrics.flat_classification_report(gold, pred, labels=labs, digits=3))
    # Item rows: (item text, price) exactly right
    hit = tot = found = 0
    for r, t in zip(test, toks):
        gt = R.build_table([[w for w, _ in line] for line in r], [[lab for _, lab in line] for line in r])
        pt = R.build_table(t, R.label(t, crf))
        g = {(x.item, x.price) for x in gt.rows}
        p = {(x.item, x.price) for x in pt.rows}
        hit, tot, found = hit + len(g & p), tot + len(g), found + len(p)
    print(f"  item rows exactly right (name + price): recall {hit}/{tot} = {hit / tot:.3f}, "
          f"precision {hit}/{found} = {hit / max(found, 1):.3f}")

    for name in ("receipt_qa_test.jsonl", "receipt_qa_test_final.jsonl"):
        if (DATA / name).exists():
            _eval_receipt_qa(R, DATA / name, normalize)


def _eval_receipt_qa(R, path, normalize):
    import json

    docs = [json.loads(line) for line in open(path, encoding="utf-8")]
    for lang in ("en", "ar"):
        rh = rt = qa_ok = qa_n = answered = 0
        for d in (d for d in docs if d["lang"] == lang):
            table = R.table_from_text(d["text"])
            got = [(normalize(x.item), x.price) for x in table.rows]
            want = [(normalize(i), p) for i, p in d["rows"]]
            # gold item name must be contained in the predicted item (sizes like "1L" may be part of it)
            rh += sum(any(wi in gi and wp == gp for gi, gp in got) for wi, wp in want)
            rt += len(want)
            for q, *must in d["qa"]:
                qa_n += 1
                a = R.answer_question(q, table, lang)
                if a is None:
                    continue
                answered += 1
                if all(normalize(m) in normalize(a.answer) for m in must):
                    qa_ok += 1
                else:
                    print(f"    ✗ [{lang}] {q} -> {a.answer}  (want {must})")
        print(f"  VEO receipts [{lang}] {path.name}: item rows {rh}/{rt}; exact answers given "
              f"{answered}/{qa_n}, correct {qa_ok}, WRONG {answered - qa_ok}; rest -> LLM")

EVALS = {
    "qa": eval_qa,
    "receipt": eval_receipt,
    "oos": eval_oos,
    "faith": eval_faith,
    "langid": eval_langid,
    "intent": eval_intent,
    "extract": eval_extract,
    "doctype": eval_doctype,
}


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in EVALS.items():
        if which in (name, "all"):
            fn()


if __name__ == "__main__":
    main()
