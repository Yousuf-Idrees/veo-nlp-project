# VEO: Natural Language Processing

VEO turns a photo of text into a spoken answer. Most of that path is language processing. This file covers **our own NLP components**: what each one does, how it is built, the data, and **measured results on held-out test sets** (2026-11-13).

Reproduce every number:
```bash
cd backend && source .venv/bin/activate
python -m scripts.eval_nlp all          # all components, held-out test sets
pytest -q app/tests/test_nlp.py          # behaviour checks + score guards
```

## The NLP pipeline

```
photo ─▶ OCR ─▶ ①Language ID ─▶ (re-read with the right OCR model)
                      │
                      ├─▶ ④Document type      ("a receipt", "a medicine label", …)
                      └─▶ ③Key information    (prices, totals, dates, expiry, …)

user says/types ─▶ ①Language ID ─▶ ②Intent ─▶ action: new picture | answer | repeat | stop | ask back
                                                 │
                                                 └─▶ LLM (Gemini) ─▶ ⑥Hallucination check ─▶ speech (TTS)
```

| # | Component | Approach | Code |
|---|---|---|---|
| ① | Language identification (EN / AR / **Arabizi**) | Script rule + trained char n-gram logistic regression | `app/nlp/lang_id.py` |
| ② | Command understanding (8 intents) | Trained word + char n-gram logistic regression, abstains when unsure | `app/nlp/intent.py` |
| ③ | Key information extraction (8 types) | Rule-based extraction of exact spans (by design, see below) | `app/nlp/extract.py` |
| ④ | Document type (6 classes) | Trained word + char n-gram logistic regression | `app/nlp/doctype.py` |
| ⑥ | Hallucination check | Pretrained multilingual NLI (mDeBERTa-v3, XNLI) + exact number check | `app/nlp/faithfulness.py` |
| ⑦ | Out-of-scope detection | Intent model + **real data from Amazon MASSIVE** (trained from scratch) | `app/nlp/intent.py` |
| ⑧ | Receipt understanding + exact answers | **CRF trained from scratch on CORD-v2** (+ VEO receipts) + receipt self-check | `app/nlp/receipt.py` |
| ⑨ | Offline question answering | Pretrained XLM-R-large SQuAD 2.0, **used as-is**, evaluated on ARCD | `app/nlp/extractive_qa.py` |

Pretrained models we *use* rather than build: PaddleOCR (reading text), Gemini (generating answers), Piper (speech), mDeBERTa NLI (inside ⑥).

The small models train in under a second from the data files when first used, so no binary model files are stored.

## Data
All datasets are in `backend/app/nlp/data/`. They are English + Arabic + Arabizi, **written by the project author**: not crowd-sourced and not real users. Test sets were kept apart from training. Where a "test" set was used to diagnose a problem, it was renamed **dev**, and a **fresh test set was written afterwards and evaluated once**.

| Component | Train | Dev | Test (evaluated once) |
|---|---|---|---|
| Language ID | 115 sentences | 35 hard cases | 50 + 35 fresh |
| Intent | 237 utterances | – | 59 utterances |
| Extraction | rules (no training) | 14 texts / 32 entities | 20 texts / 35 entities |
| Document type | 900 generated (`scripts/make_doctype_data.py`) | 42 hand-written | 42 hand-written (fresh) |
| Hallucination | pretrained NLI (threshold chosen on dev) | 28 answers | 32 answers |

## ① Language identification
VEO must know the language **before** OCR, because the English and Arabic OCR models differ. It must also know the language of what the user says, to answer in the same language.

- **Method:**
  1. If ≥ 50 % of the letters are Arabic script, the text is Arabic.
  2. Otherwise a character 1–4-gram TF-IDF + logistic regression separates **English vs Arabizi** (Arabic in Latin letters, e.g. *"el se3r kam"*). Arabizi is answered in Arabic.
- **Error analysis:** the first model labelled *"call 0123 456 789"* as Arabizi, because it had learned "digits = Arabizi". Arabizi digits sit *inside* words (*se3r*, *7abaya*), so standalone numbers are now masked before classification.

| Set | VEO | Baseline (script rule only) |
|---|---|---|
| Test (50) | **1.000** | 0.600 |
| Dev, hard cases (35) | 1.000 (0.943 before the fix) | 0.571 |
| Fresh final test (35) | **1.000** | 0.571 |

- **OCR auto-mode:** measured that the Arabic OCR model also reads Latin text, while the English one cannot read Arabic. So VEO reads with the Arabic model, runs language ID, and re-reads with the English model if the text is English.
  - Picks the right language for **9/9** text fixtures.
  - Same accuracy as choosing the language by hand.
  - Costs +1.3 s on English pictures.

## ② Command understanding (intent detection)
Decides what the user wants:

| Intent | Example |
|---|---|
| **new picture** | "read this" / "اقرأ ده" |
| **read again** | "read it again" |
| explain / summarize / translate | "what does it mean" |
| **question** about the text | "how much is the milk" |
| repeat | "say that again" |
| stop | "كفاية" |

- **Method:** word 1–2-gram + char 2–5-gram TF-IDF → logistic regression (balanced classes).
- **If the top probability is < 0.40, VEO asks a short clarifying question instead of guessing.**

| Test (59) | Accuracy | Wrong actions | Asked instead |
|---|---|---|---|
| **VEO model** | 0.831 (0.881 without abstaining) | **3** | 7 |
| Keyword rules | 0.814 | 11 | 0 (rules never ask) |

Accuracy vs. coverage on the test set:

| Threshold | Answers given | Accuracy on those |
|---|---|---|
| 0.0 | 59/59 | 0.881 |
| 0.4 (used) | 52/59 | 0.942 |
| 0.5 | 43/59 | 1.000 |

For a voice assistant, *doing the wrong thing* is worse than asking, which is why 0.4 was chosen.

## ③ Key information extraction
Finds **PRICE, TOTAL, PERCENT, DATE, EXPIRY, TIME, PHONE, QUANTITY**.
- **Rule-based on purpose:** every result is an *exact span of the OCR text*, so a number can never be changed or invented. That's a hard safety rule of the project, and a statistical tagger couldn't guarantee it.
- Context words decide the role. "Expiry", "صالح حتى" and "Best before" make a date an **EXPIRY**; "Total" and "الإجمالي" make a price a **TOTAL**; "Produced" marks a production date.
- Dates are not reinterpreted (20/01/2027 could be dd/mm or mm/dd).

| Set | Precision | Recall | F1 |
|---|---|---|---|
| Dev (32 entities) | 1.000 | 1.000 | 1.000 |
| Test (35 entities, evaluated once) | **1.000** | **1.000** | **1.000** |
| **Real OCR output** of the fixture photos (16 entities) | 0.933 | 0.875 | **0.903** |

- **Error analysis on real OCR:** OCR glued Arabic labels to numbers ("الحجم٢٥٠ مل"), so the rules now allow an Arabic letter right before a number.
- The 2 remaining misses are OCR problems, not extraction problems: a reordered Arabic percent sign, and a blurry photo that correctly gave no text.

## ④ Document type classification
Six classes: **receipt, menu, sign, medicine, product label, document**. Used to:
- tell the user what they're looking at,
- **flag medicine labels as sensitive without relying on the LLM**, and
- give the LLM a layout hint.

Method: word 1–2-gram + char 2–5-gram TF-IDF → logistic regression. Numbers are masked so it learns layout ("item + number"), not specific prices.

| Set | VEO | Keyword rules |
|---|---|---|
| Dev (42) | 1.000 | 0.976 |
| **Fresh test (42, evaluated once)** | **0.738** | 0.524 |

**Honest history:**
1. The first version was trained on narrow generated data and **lost to the keyword rules** (0.786 vs 0.976).
2. Those rules had been written right after the test set, so they were biased in their own favour.
3. The generator was broadened, the old test set became **dev**, and a **new test set** was written.
4. On that fresh set the model beats the rules clearly.

**Main remaining confusion:** menu vs receipt vs product label, which are all "item + number" lists.

## ⑥ Hallucination check
After the LLM answers, VEO checks **each sentence** of the answer against the OCR text:
1. **Number check (exact):** every number in the sentence must appear in the text.
2. **NLI:** a multilingual NLI model gives P(the text entails the sentence). A sentence below 0.5 is flagged.

Disclaimer sentences ("not medical advice") are skipped. Results are shown as a warning; they never block or change the answer.

**Model choice (dev set):**

| NLI model | Dev AUROC | Speed |
|---|---|---|
| multilingual-MiniLMv2-L6 | 0.969 | 5 ms |
| **mDeBERTa-v3-base-xnli** (used) | **1.000** | 121 ms |

The threshold 0.5 is the middle of the dev range with zero errors (0.4–0.7).

**Test set (32 answers; 18 hallucinations: wrong number, invented fact, negation, wrong item, wrong translation):**

| Variant | Hallucinations caught | False alarms | Accuracy |
|---|---|---|---|
| Numbers only | 7/18 | 0/14 | 0.656 |
| NLI only | 17/18 | 2/14 | 0.906 |
| **NLI + numbers (VEO)** | **18/18** | 2/14 | **0.938** |

- **Limitation:** both false alarms are **cross-language** (an English answer about Arabic text and the reverse). The UI marks cross-language checks as less reliable.
- The number check can't see numbers written as words ("عشرة" for ١٠), but NLI covered that case in the live test.

## Features trained/evaluated on real public datasets (2026-11-20)
No fine-tuning of large models: ⑦ and ⑧ are small models **trained from scratch in seconds** on real data; ⑨ is a pretrained model **used as-is**. Licenses and credits: `backend/app/nlp/data/ATTRIBUTION.md`.

### ⑦ Out-of-scope detection (Amazon MASSIVE, CC-BY-4.0)
**Problem, measured first:** people will ask a wearable things it can't do ("set an alarm", "what's the weather"). On 1,000 real requests from MASSIVE's test split (Arabic + English), the old intent model took a **wrong action 307 times**: it sent them to the LLM as questions about the text, or took a new picture.

**Method:**
- Add an `out_of_scope` class trained on real MASSIVE requests.
- Exclude MASSIVE intents that overlap VEO's own: `audio_volume_mute` ≈ stop, `qa_definition` ≈ explain.
- Say "out of scope" only if P ≥ 0.80; otherwise fall back to the best VEO intent.
- **Training size (500/language) and the 0.80 threshold were chosen on DEV sets** (MASSIVE dev + a new VEO dev set), with 0 real commands wrongly rejected on dev.

**Honest history:** the first version (2,000 out-of-scope examples, no threshold) cut out-of-scope wrong actions to 15/1000, but **wrongly rejected 8 real VEO commands**. Tuning on dev fixed that.

| Test (never used for training/tuning) | Before | **With out-of-scope** |
|---|---|---|
| MASSIVE test: 1,000 real out-of-scope requests → **wrong actions** | 372 | **27** |
| … answered "I can only help with reading text" | 0 | 813 |
| Fresh VEO commands (40): accuracy / wrong actions | 0.900 / 1 | 0.900 / 2 |
| Older VEO commands (59): wrong actions | 4 | 5 |

The "before" numbers include the receipt-question training examples added for ⑧.

### ⑧ Receipt understanding (CORD-v2, CC-BY-4.0)
Turns a receipt into a **table** (item, quantity, price, subtotal, tax, total, cash, change) and answers "cheapest item?", "most expensive?", "how many items?", "total?", "price of X?" **by calculation**, not by the LLM.

**Method:**
- A **CRF** (conditional random field) labels every word, using word shape, number format, position in the line and keywords like *total*, *الإجمالي*.
- It is **trained from scratch in ~1.5 s** on CORD's 800 real receipts plus 400 generated VEO-style EN/AR receipts (`scripts/make_receipt_data.py`).
- Regularisation (c1 = 0.3, c2 = 0.1) was chosen on CORD dev; dev F1 was 0.949–0.956 across all settings tried.
- **Receipt self-check:** an exact answer is given only if the item prices **add up to the printed subtotal or total**. Otherwise the table isn't trusted and the question goes to the LLM.

**CORD-v2 test (100 real receipts, 2,356 words):**

| Model | micro-F1 (9 labels) |
|---|---|
| Rule baseline ("last number on a line = price") | 0.720 |
| **CRF** | **0.941** |

Item rows exactly right (name + price): recall 0.925, precision 0.885.

**VEO receipts, honest history:**
1. Trained on CORD alone, VEO's English receipts got only 9/16 rows and **5 wrong "exact" answers**.
2. Arabic receipts got 0 rows, since CORD has no Arabic.
3. Adding VEO-style training receipts and the self-check fixed that set (now dev: EN 21/21, AR 6/6 answered correctly, 0 wrong).
4. A **fresh test set** was then written and evaluated once:

| Fresh VEO receipt test | Item rows | Exact answers given | Correct | **Wrong** |
|---|---|---|---|---|
| English (5 receipts, 13 questions) | 12/12 | 10 | 10 | **0** |
| Arabic (3 receipts, 9 questions) | 9/9 | 7 | 7 | **0** |

The 3 English questions not answered exactly are the deliberate hard cases:
- an OCR-misread price ("3O.00"), where the sum fails, so it isn't trusted;
- a menu without a total, which can't be verified.

Both correctly went to the LLM.

### ⑨ Offline question answering (ARCD, MIT; model used as-is)
When the LLM is unavailable (no key, quota used up, outage), questions are still answered by **quoting the exact span of the text**. It can't invent anything, and it can say "not in the text".

**Model choice on ARCD train (used as dev, 150 Arabic questions):**

| Model | EM | F1 | Speed |
|---|---|---|---|
| xlm-roberta-base-squad2-distilled | 0.247 | 0.517 | 52 ms |
| xlm-roberta-base-squad2 | 0.193 | 0.487 | 52 ms |
| **xlm-roberta-large-squad2** (used) | **0.293** | **0.627** | 169 ms |

The "not in the text" threshold is 0.10: dev F1 is flat up to 0.10 and drops after.

**Test (evaluated once):**

| Set | Result |
|---|---|
| ARCD validation (702 Arabic questions) | **EM 0.353, F1 0.650** (zero-shot: the model never saw Arabic QA training) |
| VEO texts, answerable (16, EN + AR) | **15/16 exact** (EM 0.938) |
| VEO texts, NOT answerable (4) | **4/4** correctly said "not in the text" |

The one miss was a refusal (score 0.11, near the threshold), not a wrong answer.

### Not built: Arabizi → Arabic transliteration
The only public dataset found (`arbml/Arabizi_Transliteration`, 21.5K pairs) has **no license**, so it wasn't used. Next candidate: OCR spelling correction (noisy-channel model on openly licensed text).

## Live end-to-end (browser → backend → Gemini), 2026-11-13
| Input | NLP result | Final answer |
|---|---|---|
| Arabic menu photo, auto | detected **Arabic**, **menu (94 %)**, 3 prices extracted exactly | – |
| *"el ta3meya b kam"* | **Arabizi → Arabic**, **question (88 %)** | Gemini: "سعر الطعمية عشرة جنيه." → **✓ check passed**, Arabic audio |
| *"say that again"* | **repeat (94 %)** | audio replayed |
| *"كفاية"* | **stop (90 %)** | audio stopped |
| *"read this"* | **new picture (95 %)** | app asks for a new picture |
| English receipt photo, auto | **English**, **receipt (99 %)**, 6 facts | – |
| *"how much were the eggs?"* | **question (88 %)** | "The eggs were 85.00 EGP." → **✓ check passed** |

## Limitations (overall)
- All datasets were written by one author, so they're small and stylistically uniform. Real users (dialects, typos, speech-recognition errors) will score lower. Collecting real utterances is the most valuable next step.
- Photos are SIMULATED (synthetic fixtures), not real OV7670 captures.
- Arabizi coverage is Egyptian-style.
- Document type is the weakest component (0.738).
- Receipt understanding works on receipts with a printed total. Menus and receipts without totals are never "verified", so they always go to the LLM.
- Offline QA answers with a short quote, not a full sentence. Explain / summarize / translate still need the LLM.
