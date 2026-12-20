# Testing

## Run
```bash
cd backend && source .venv/bin/activate
pytest -q                                   # 164 offline tests, ~30 s (real OCR, TTS, NLP; no AI calls)
python -m scripts.eval_nlp all              # NLP components on held-out test sets (docs/nlp.md)
pytest -m live -s                           # LIVE Gemini tests: network + uses API quota
python -m scripts.eval_ocr                  # OCR accuracy table (default config)
python -m scripts.eval_ocr --variants sweep # preprocessing comparison (~3 min)
pip install -r requirements-dev.txt && python -m scripts.eval_tts   # speech -> Whisper -> CER
cd ../frontend && npm test && npm run build  # web app unit tests + type-check
```

## Test images
`backend/app/tests/fixtures/` holds 10 **synthetic** stand-in images (1280×960 JPEG) with ground-truth `.txt` files. They are not OV7670 captures, so every result from them is **SIMULATED**. Test/eval code reduces them to OV7670-like frames:
- 320×240 gray8 (`gray_320x240`)
- 160×120 RGB565, encoded and then decoded through the real decode path (`rgb565_160x120`)

## Phase 1: upload + decode (SIMULATED), 2026-11-12
| Test | What it checks |
|---|---|
| `test_rgb565_known_pixels` | Pure R/G/B/white/black decode exactly |
| `test_byte_order_matters` | BE and LE give different results |
| `test_rgb565_roundtrip_qqvga` ×20 | Every fixture at 160×120, BE and LE: decode error ≤ RGB565 quantization (R/B ≤ 7, G ≤ 3) |
| `test_gray8_roundtrip_qvga` ×10 | Every fixture at 320×240 gray: decodes exactly |
| `test_upload_*` | HTTP 200 with correct metadata (OCR stubbed in these tests only) |
| Error tests | `size_mismatch`, `empty_body`, unknown format, invalid/negative/too-large dimensions, missing params, oversize (413), max size accepted |

Also checked by hand with curl against `uvicorn`.

## Phase 2: OCR (SIMULATED), 2026-11-12
Engine: PaddleOCR 3.7 (CPU). English uses `PP-OCRv6_medium_det`/`_rec`. Arabic uses `PP-OCRv5_server_det` and `arabic_PP-OCRv5_mobile_rec`. **Verified:** both load and run on this laptop.

CER = character edit distance / reference length, with whitespace collapsed and line breaks ignored. No case or digit normalization.

### Results with the default config (2× upscale, max side 1280 px)
| Condition | ok | low_quality | no_text | Mean CER (all) | Mean CER (`ok` only) | Max CER (`ok`) |
|---|---|---|---|---|---|---|
| full 1280×960 (reference) | 6 | 3 | 1 | 0.021 | 0.000 | 0.000 |
| **gray 320×240** | **8** | 1 | 1 | 0.090 | 0.024 | 0.171 |
| RGB565 160×120 | 2 | 6 | 2 | 0.246 | 0.000 | 0.000 |

Per image, 320×240 gray:

| Image | Status | CER | Notes |
|---|---|---|---|
| en_sign_01, en_page_01, en_label_01, en_receipt_01 | ok | 0.000 | Dates, amounts, % exact |
| ar_sign_01, ar_menu_01 | ok | 0.000 | Arabic-Indic prices exact |
| ar_page_01 | ok | 0.024 | Missing `:` and `.` |
| **ar_label_01** | **ok** | **0.171** | **Bad `ok`:** `١٠٠٪` read as `٪١۰۰` (percent first; U+06F0 zero instead of U+0660), missing `:` |
| en_blurry_01 | low_quality | — | Correct: only 1 of 3 lines was detected, 10 px tall |
| none_notext_01 | no_text | — | Correct |

At 160×120 only the two big signs (en_sign, ar_sign) come back `ok`, and both are exact. Every other text image comes back `low_quality`, with raw CER 0.04–0.39.

### Preprocessing (sweep, mean CER over the 8 text images)
| Variant | 160×120 RGB565 | 320×240 gray |
|---|---|---|
| none | 0.321 | 0.104 |
| CLAHE | 0.356 | 0.107 |
| **upscale 2× (chosen)** | **0.221** | 0.104 |
| upscale 2× + CLAHE | 0.232 | 0.106 |
| upscale 4× | 0.226 | 0.101 |
| upscale 4× + CLAHE | 0.215 | 0.129 |

These numbers predate the line-ordering fix, so the receipt inflates every row equally. CLAHE is not used because it gave no consistent gain. 4× is not worth roughly 2× the time.

### Status rules (calibrated on these fixtures, must be re-checked on real captures)
- Drop words with confidence < 0.5.
- Drop "edge artifacts": ≤ 2 characters in a box taller than ⅓ of the frame. These were the card edges read as `1` / `口`.
- `low_quality` if the char-weighted mean confidence is < 0.8, **or any line is under 13 px tall**. At 160×120, lines under 13 px had CER 0.2–0.5. This rule is conservative: it also flags en_label at 160×120 (CER 0.04).
- Lines are grouped after rotating the boxes by the median text angle. This fixed the skewed two-column receipt (CER 0.64 → 0.00).

### Known failures and limits
- **Blurry tiny text at 160×120 → `no_text`, not `low_quality`.** The detector finds nothing. Sharpness (Laplacian variance) can't separate it from the plain no-text image there (84 vs 86). The UI/TTS should word `no_text` as "No readable text found; if there is text, move closer."
- **Arabic numbers with `٪`** can come back reordered or in mixed digit sets while still marked `ok` (ar_label_01).
- Arabic at full resolution often comes back `low_quality` (model confidence 0.75–0.79 even when CER ≤ 0.11). That doesn't affect OV7670-size frames.
- `lang` must be given. There is no automatic language detection.
- **Takeaway for the firmware:** 320×240 grayscale reads 8/10 fixtures vs 2/10 for 160×120 RGB565. Whether 320×240 gray (76,800 B) fits on the ESP32 without PSRAM is **Unverified**.

**Not verified:** any real OV7670 frame, real lighting/focus/motion blur, or ESP32 upload. All thresholds above must be re-measured on real captures (Phase 8).

## Phase 3: AI interpretation (SIMULATED frames, real Gemini), 2026-11-12

### Offline (every `pytest -q` run, no network)
The AI is replaced by a **test-only** fake in these tests. They check:
- `read` and unusable captures never call the model
- prompt contents: OCR text, question, history, target language
- translate goes to the other language
- `not_in_text` is not a recapture, while `text_unclear` is
- number check, including Arabic-Indic digits
- context replace / expire / turn limit
- API errors (409/422/429/502/503)
- Gemini adapter fallback: 5xx and 429 move to the next model, all-429 is a quota error, a bad key stops immediately

### Live (`pytest -m live`): real PaddleOCR on SIMULATED 320×240 frames, then real Gemini
Four runs on 2026-11-12. The prompt/schema changed between run 2 and run 3: the model's `unclear` flag was split into a `verdict` field, and the instruction "never mention OCR" was added.

| Test | Result | Actual answer (abridged) |
|---|---|---|
| Receipt: explain → "How much was the milk?" → "And the eggs?" | **PASS** (runs 2, 3) | "…bread for 15.00 EGP, 1 liter of milk for 32.50 EGP, and 12 eggs for 85.00 EGP. The total cost is 132.50 EGP." / "…32.50 EGP." / "The 12 eggs were 85.00 EGP." (follow-up used history) |
| Label: "When does it expire?" | **PASS** (runs 2, 3) | "The orange juice expires on 20/01/2027." |
| Sign: "What is the price of this door?" | **PASS** (run 3, new schema) | "The text does not mention the price of the door." → `answered=false`, `needs_recapture=false` |
| Arabic sign: translate | PASS in run 2 only (old prompt); runs 3–4 blocked by outage/quota | "Emergency exit. No standing in front of the door." |
| Arabic menu: "كم سعر الفول؟" in Arabic | PASS in run 2 only (old prompt); runs 3–4 blocked | "سعر الفول ١٥ جنيه." |
| English page: summarize in Arabic | **PASS** (runs 2, 4) | Run 4 kept "12" and "14 March 2024". Run 2 wrote 12 as a word and dropped the date |
| Medical label (synthetic text): flagged `sensitive` | **NOT VERIFIED**: quota exhausted | — |
| Instructions inside the text are ignored (synthetic text) | **NOT VERIFIED**: not run before quota ran out | — |

### Gemini availability observed on 2026-11-12 (this key, free tier)
- `gemini-2.5-flash`: 404, retired for new users.
- `gemini-3.8-flash`: failed on every live request (503/504). Moved to the last fallback.
- `gemini-3.5-flash`: 2–8 s when available, with occasional 503/504.
- **Free-tier quota: 20 requests/day per model** (429 `RESOURCE_EXHAUSTED`). Test runs alone exhausted it. Real daily use will need a paid tier or a much lower call volume.
- Errors seen were handled correctly: fallback to the next model, then `502 ai_unavailable` or `429 ai_quota_exceeded`, never a made-up answer.

### Known limits
- Text only: Gemini never sees the image, so questions about colors, objects or layout can't be answered (by design for now).
- Summaries may spell numbers as words or drop them (run 2). `unverified_numbers` only catches *digits* that weren't in the text.
- `needs_recapture`/`answered` come from the model's own verdict and are not independently verified.
- Spoken-answer length is controlled by the prompt (≤ 3 sentences), not enforced in code.

## Phase 4: speech output (TTS), 2026-11-12

### Offline tests (in `pytest -q`, real Piper)
- WAV header, resampling length, stereo L = R
- Real EN and AR speech is non-silent with a plausible duration
- Capture → ask → audio → repeat (byte-identical), 44.1 kHz stereo, a recapture message has audio, old answer → 404, bad format → 422, voices missing → 503
- Speech-text cleanup: dates, pauses, Arabic `٪` and `٫`. A **phoneme-level** test checks that "بالمئة" and "فاصل" are really in the Arabic speech.

### Intelligibility (`scripts/eval_tts.py`)
Real VEO texts (fixture read-outs and real Gemini answers from Phase 3) → WAV at 16 kHz mono, exactly as served → Whisper `small` → CER after normalization. **Whisper stands in for a listener; this is not a human listening test.**

| Version | EN mean / max CER | AR mean / max CER |
|---|---|---|
| Piper defaults, no text cleanup | 0.087 / 0.316 | 0.089 / 0.217 |
| **Final: calmer + 15 % slower + speech cleanup** | **0.024 / 0.104** | **0.049 / 0.094** |
| Online Microsoft voices (2026-12-17): Ava (EN) / Egyptian Salma (AR), same cleanup | 0.002 / 0.014 | 0.114 / 0.471 |

Final run, selected (said → heard):
- "The 1 liter of milk was 32.50 EGP." → "The one liter of milk was 32.50 EGP."
- "100% Natural - No Sugar Added" → "100% natural no sugar added."
- "سعر الفول ١٥ جنيه." → "سعر الفول كمسة عشر جنيه". Number correct; "خ" sounds like "k".
- "خصم ٢٠٪ على كل المنتجات" → "خصم عشرون بالمئة على كل المنتجة". Before the fix, the % was silent.
- "The orange juice expires on 20/01/2027." → "…2001, 2027". Phonemes confirm the speech is "twenty, zero one, two thousand twenty seven"; Whisper merged the words.

Settings comparison (16 number-heavy takes): defaults 0.092 mean / 0.217 max; calmer 0.086 / 0.190; **calmer + slower 0.074 / 0.136 (chosen)**.

Live server (curl): Arabic menu frame → OCR `ok` → `read` → audio 200 `audio/wav`. `afinfo` reports 1 ch 16000 Hz Int16, 10.26 s, 328,468 B. At 44.1 kHz stereo: 2 ch, 44100 Hz, 1,781,804 B. Logs show metadata only.

### Online voices, edge-tts (2026-12-17)
`python -m scripts.eval_tts --engine edge`: the same 12 phrases, Whisper `small`. Run twice. The audio was byte-identical both times and gave the same CERs (EN 0.002 both runs; AR 0.110 in run 1 and 0.114 in run 2, mean of the 6 phrases).
- English, `en-US-AvaNeural`: 5 of 6 phrases exact. The only miss was "Sara" → "Sarah".
- Arabic, `ar-EG-SalmaNeural`: almost all the error is **one phrase**. "سعر الفول ١٥ جنيه." was heard as "سعر 1015 بني" (run 1: "سعر 1515 بني"). Without it, the other 5 phrases average 0.042 (Piper's average over its 6 phrases was 0.049). Other misses were small: "الطوارئ" → "الطواري" and "مانجو" → "منجو".
- **Caution:** Whisper is biased toward formal Arabic, and Salma speaks Egyptian, so how she says "١٥" (likely Egyptian "خمستاشر") may be what Whisper mishears. A native listener must check this before we say the voice is worse or better on numbers. In earlier live use on the glasses, Salma read "القهوة بـ 50 جنيه، والكيكة بـ 70 جنيه، والمية بـ 30 جنيه" correctly by ear (owner check, not measured).
- Speed: online synthesis took 1.2–2.3 s per phrase, with one at 4.95 s.
- **Timeouts:** in run 1, 3 of 15 online requests did not finish within 5 s and Piper took over automatically. The eval retried those phrases and scored only real online audio. Run 2 had 0 timeouts. In real use a timeout means that answer is spoken by Piper.
- Offline tests mock edge-tts (`conftest.py` blocks it in every test). The `test_tts_chain.py` tests cover: online voice used, any error → Piper, a hanging download → Piper in under 2 s, Piper-only mode, and per-language settings.

### Known limits
- Arabic voice accent: "خ" is often heard as "ك". Words and numbers stay recognizable to Whisper, but a native-speaker listening test is still needed.
- Piper output varies slightly between renders. The repeat cache makes the *same* request identical.
- Mixed-language answers (Arabic words inside an English answer) are spoken by the answer-language voice only.
- Nothing has been played on the ESP32 or earbuds (Phase 9).

## Phase 5: companion web app, 2026-11-12

### Unit tests (`npm test`, 15 passing)
- Browser RGB565 encoder produces the **same bytes as the backend test vectors** (`F800 07E0 001F FFFF 0000`); gray weights; 4:3 center crop.
- API client: sends raw bytes with width/height/format/lang, sends task/answer_lang/frame_id/question, maps backend error codes, network failure → `backend_unreachable`. Fetch is stubbed here: these tests check what the app sends, not the backend.
- i18n: EN and AR have the same keys, none empty, Arabic strings really are Arabic, every backend error code has a message.
- `npm run build` (TypeScript type-check + bundle) and `npm run lint` (oxlint): clean.

### Real browser run (Playwright → Vite dev server → real backend)
| Step | Result |
|---|---|
| Open app | Backend "Online" from a real `/health`; ESP32 "Not connected: hardware not built yet"; Ask buttons disabled until a picture exists |
| Choose `en_receipt_01.jpg` (EN) | Browser made a 320×240 gray8 frame (76,800 B) → backend OCR `ok`, 6 lines, **exact** (all amounts) |
| Read | Answer = OCR text, source "Text as read", audio fetched (`GET /api/v1/audio/…` 200) and **playing** |
| Stop / Repeat | Stop mid-playback → stopped. Repeat → playing again from the browser's copy (1 WAV download total) |
| Ask "How much was the milk?" | Error banner "The AI service is busy or down right now" with Retry. Backend log: 3.5-flash 429, 3.5-flash-lite 503, 3.8-flash 429. **Correct handling; no AI answer could be seen in the browser that day** |
| Switch to العربية | `<html dir="rtl" lang="ar">`, every heading/button in Arabic, layout mirrored (screenshot checked) |
| Choose `ar_menu_01.jpg` (AR) → اقرأ | OCR exact incl. ١٥ / ١٠ / ٤٥, text and answer shown RTL, Arabic audio playing |
| Backend stopped, choose `none_notext_01.jpg` | Status "غير متصل" (offline), Arabic "can't reach the backend" error with Retry |
| Backend restarted → Retry | Status back to online, same frame resent, `no_text` shown with the move-closer message |
| اشرح (Explain) on the no-text picture | Fixed Arabic recapture message, source "النظام" (system), audio playing. Backend log `model=None` (no AI call) |

Issues found in that run and fixed: the raw English audio state ("stopped") showed in the Arabic UI; an English question was displayed bidi-flipped in the RTL input (now `dir="auto"`); the old question stayed after a new capture (now reset).

### Not verified
- A successful Gemini answer shown in the browser (quota/outage). The same backend path passed in Phase 3 live tests.
- Laptop-camera capture: code path exists, but the automated browser has no camera, so it wasn't exercised.
- Mic button (Web Speech API): not exercised, and not tested on a phone or with earbuds.
- Browsers other than Playwright's Chromium.

## Phase 6: firmware build, 2026-11-12 (UNTESTED ON HARDWARE)
- `pio run` (`espressif32@8.0.0`, Arduino core 3.3.12, `board = esp32dev`): **SUCCESS**.
  - 320×240 gray (default, placeholder config): RAM 60,864 B (18.6 %), flash 1,245,541 B (39.6 % of 3 MB).
  - 160×120 RGB565 via a real `config.h`: SUCCESS, same sizes.
  - First build found one real bug (missing `#include <WiFi.h>`), fixed. The only remaining warning is the intended "config.h missing" notice.
- OV7670 driver support checked in the compiled library and upstream source (`docs/hardware.md`).
- **Not tested at all:** booting, camera detection, capture, Wi-Fi, upload, button, runtime RAM (frame buffer + Wi-Fi are allocated at runtime and not in the static RAM number). Nothing about the firmware is verified beyond compiling.

## NLP features, 2026-11-13
Full method, data and results are in **`docs/nlp.md`**. Summary on held-out test sets:

| Component | Test result | Baseline |
|---|---|---|
| Language ID (EN/AR/Arabizi) | 1.000 (85 sentences, 2 sets) | script rule 0.57–0.60 |
| Intent (8 classes) | 3 wrong actions / 59 (+7 asked back) | keyword rules: 11 wrong |
| Key info extraction | F1 1.000 on clean text; **0.903 on real OCR output** | – |
| Document type (6 classes) | 0.738 (fresh test) | keyword rules 0.524 |
| Hallucination check | caught 18/18, 2 false alarms / 14 (both cross-language) | numbers only: 7/18 |
| Out-of-scope (MASSIVE test, 1,000 real requests) | wrong actions 27 | 372 without it |
| Receipt CRF (CORD-v2 test, 100 receipts) | micro-F1 0.941; fresh VEO receipts: 17 exact answers, **0 wrong** | rules 0.720 |
| Offline QA (ARCD validation, 702) | EM 0.353 / F1 0.650; VEO texts 15/16 + 4/4 "not in text" | – |

- `app/tests/test_nlp.py`: behaviour tests + **score guards** (fails if a change drops below the reported scores).
- `test_command_api.py`: `/command` routing, Arabizi → Arabic answers, medicine → sensitive, hallucination check attached to AI answers.
- `test_ocr_integration.py`: `lang=auto` reads 5 fixtures exactly with the right language.
- Browser end-to-end (Playwright, real Gemini) is in `docs/nlp.md` "Live end-to-end". The first successful AI answers seen in the browser were "سعر الطعمية عشرة جنيه." and "The eggs were 85.00 EGP.", both passing the check.
