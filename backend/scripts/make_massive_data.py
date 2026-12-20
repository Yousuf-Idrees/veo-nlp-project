"""Build VEO's out-of-scope (OOS) data from Amazon MASSIVE 1.1 (CC-BY-4.0).

MASSIVE = real voice-assistant requests (alarms, weather, music, ...). None of them are
VEO's job, so they are realistic "out of scope" examples. Intents that overlap VEO's own
(mute ~ stop, qa_definition ~ explain) are excluded.

Run from backend/:  python -m scripts.make_massive_data
Downloads ~40 MB once to ~/.cache/veo/datasets/. Writes fixed, seeded samples:
  app/nlp/data/oos_train.tsv  (from MASSIVE train split)
  app/nlp/data/oos_dev.tsv    (from MASSIVE dev split, for tuning)
  app/nlp/data/oos_test.tsv   (from MASSIVE test split, never used for training or tuning)
"""

import csv
import json
import random
import tarfile
import urllib.request
from pathlib import Path

from app.nlp.textutil import DATA

URL = "https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.1.tar.gz"
CACHE = Path.home() / ".cache" / "veo" / "datasets" / "amazon-massive-dataset-1.1.tar.gz"
LOCALES = {"en-US": "en", "ar-SA": "ar"}
EXCLUDE = {"audio_volume_mute", "qa_definition"}  # overlap VEO's stop / explain
PER_LANG = {"train": 1000, "dev": 250, "test": 500}


def load() -> list[dict]:
    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {URL}")
        urllib.request.urlretrieve(URL, CACHE)
    rows = []
    with tarfile.open(CACHE) as tar:
        for loc in LOCALES:
            f = tar.extractfile(f"1.1/data/{loc}.jsonl")
            rows += [json.loads(line) for line in f]
    return rows


def main():
    rows = [r for r in load() if r["intent"] not in EXCLUDE]
    rnd = random.Random(7)
    for part, n in PER_LANG.items():
        out = []
        for loc, lang in LOCALES.items():
            pool = [r for r in rows if r["locale"] == loc and r["partition"] == part]
            out += [(lang, r["intent"], r["utt"]) for r in rnd.sample(pool, n)]
        path = DATA / f"oos_{part}.tsv"
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(["label", "lang", "massive_intent", "text"])
            w.writerows(("out_of_scope", lang, intent, utt) for lang, intent, utt in out)
        print(f"wrote {len(out)} rows -> {path.name}")


if __name__ == "__main__":
    main()
