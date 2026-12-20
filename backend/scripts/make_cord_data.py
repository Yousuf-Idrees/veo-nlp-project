"""Convert CORD-v2 receipts (CC-BY-4.0, naver-clova-ix/cord-v2) into VEO's line/word format.

Reads ONLY the `ground_truth` column remotely (no images, ~1 s per file). For each receipt,
words are grouped into lines by CORD's row_id, lines ordered top-to-bottom, words left-to-right,
and each word gets a coarse label:
  ITEM, QTY, UNIT_PRICE, PRICE, SUBTOTAL, TAX, TOTAL, CASH, CHANGE, O

Run from backend/:  python -m scripts.make_cord_data   (needs requirements-dev.txt: pyarrow)
Writes app/nlp/data/cord_{train,dev,test}.jsonl  (800 / 100 / 100 receipts).
"""

import json
from collections import defaultdict

from app.nlp.textutil import DATA

REPO = "datasets/naver-clova-ix/cord-v2"
SPLITS = {"train": "train-", "dev": "validation-", "test": "test-"}

LABELS = {
    "menu.nm": "ITEM", "menu.sub_nm": "ITEM",
    "menu.cnt": "QTY", "menu.sub_cnt": "QTY",
    "menu.unitprice": "UNIT_PRICE", "menu.sub_unitprice": "UNIT_PRICE",
    "menu.price": "PRICE", "menu.sub_price": "PRICE",
    "sub_total.subtotal_price": "SUBTOTAL",
    "sub_total.tax_price": "TAX", "sub_total.service_price": "TAX",
    "total.total_price": "TOTAL",
    "total.cashprice": "CASH", "total.creditcardprice": "CASH",
    "total.changeprice": "CHANGE",
}


def receipt_lines(gt: dict) -> list[list[list[str]]]:
    rows = defaultdict(list)  # row_id -> [(x, y, text, label)]
    for vl in gt["valid_line"]:
        label = LABELS.get(vl["category"], "O")
        for w in vl["words"]:
            if w.get("is_key") == 1:  # printed key like "TOTAL": text, not a value
                lab = "O"
            else:
                lab = label
            q = w["quad"]
            rows[w.get("row_id", id(w))].append((q["x1"], q["y1"], w["text"], lab))
    ordered = sorted(rows.values(), key=lambda ws: min(y for _, y, _, _ in ws))
    return [[[t, lab] for _, _, t, lab in sorted(ws)] for ws in ordered]


def main():
    import pyarrow.parquet as pq
    from huggingface_hub import HfFileSystem

    fs = HfFileSystem()
    files = sorted(fs.glob(f"{REPO}/**/*.parquet"))
    for split, prefix in SPLITS.items():
        out = []
        for f in (f for f in files if f.split("/")[-1].startswith(prefix)):
            col = pq.ParquetFile(fs.open(f)).read(columns=["ground_truth"]).column("ground_truth")
            out += [{"lines": receipt_lines(json.loads(v.as_py()))} for v in col]
        path = DATA / f"cord_{split}.jsonl"
        with open(path, "w", encoding="utf-8") as fh:
            for r in out:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"{split}: {len(out)} receipts -> {path.name}")


if __name__ == "__main__":
    main()
