# Third-party data used by VEO's NLP

| File(s) | Source | License | How it's used |
|---|---|---|---|
| `oos_train.tsv`, `oos_dev.tsv`, `oos_test.tsv` | **Amazon MASSIVE 1.1**, FitzGerald et al. 2022, arXiv:2204.08582, en-US + ar-SA. Seeded sample via `scripts/make_massive_data.py` | CC-BY-4.0 | Real voice-assistant requests used as **out-of-scope** examples |
| `cord_train.jsonl`, `cord_dev.jsonl`, `cord_test.jsonl` | **CORD-v2**, Park et al. 2019 (`naver-clova-ix/cord-v2`). Text labels only, converted by `scripts/make_cord_data.py` | CC-BY-4.0 | Training/testing the **receipt CRF** |
| (downloaded at evaluation time, not stored) | **ARCD**, Mozannar et al. 2019 (`hsseinmz/arcd`) | MIT | Evaluating **offline extractive QA** |

Pretrained models (downloaded on first use, not stored in the repo):
- `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7` (MIT), for the hallucination check
- `deepset/xlm-roberta-large-squad2` (CC-BY-4.0), for offline extractive QA

All other files in this folder were written for VEO by the project author.
