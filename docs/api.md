# VEO Backend API (`/api/v1`)

Status: Phases 1–6 + NLP features. **Verified** with pytest (98 offline tests, plus live Gemini tests, see `docs/testing.md`) on 2026-11-12. Only SIMULATED frames so far; not yet tested from an ESP32.

## `GET /api/v1/health`
`200 {"status": "ok", "version": "0.1.0"}`

## `POST /api/v1/frames`
Upload one raw camera frame. It is decoded and OCR'd in memory, then the pixels are discarded. Nothing is written to disk. The OCR result becomes the **last capture** (see `/ask`), replacing the previous one.

Query params (all required except `lang`):

| Param | Type | Notes |
|---|---|---|
| `width` | int | 1..`MAX_FRAME_WIDTH` (default 640) |
| `height` | int | 1..`MAX_FRAME_HEIGHT` (default 480) |
| `format` | enum | `gray8`, `rgb565_be`, `rgb565_le` |
| `lang` | enum, optional | `auto` (default: VEO's language ID picks the OCR model), `en`, or `ar` |

Body: raw pixels, `Content-Type: application/octet-stream`, row-major, no header, no padding. The length must equal `width × height × bpp`.

| Format | Bytes/pixel | Layout |
|---|---|---|
| `gray8` | 1 | 0 = black, 255 = white |
| `rgb565_be` | 2 | 16-bit `RRRRRGGG GGGBBBBB`, high byte first |
| `rgb565_le` | 2 | same 16-bit value, low byte first |

The sender states the byte order explicitly. Which order the firmware will actually send is **Unverified** until the OV7670 is wired up (Phase 8).

Example sizes: 160×120 `rgb565_*` = 38,400 B; 320×240 `gray8` = 76,800 B.

```bash
curl -X POST -H 'Content-Type: application/octet-stream' \
  --data-binary @frame.bin \
  'http://127.0.0.1:8000/api/v1/frames?width=160&height=120&format=rgb565_be'
```

`200` response (real output, SIMULATED 320×240 gray frame of `ar_sign_01`):
```json
{"frame_id": "9dabcab2716946baa1f7bf29c6cddd1d", "width": 320, "height": 240,
 "pixel_format": "gray8", "received_bytes": 76800, "decoded_channels": 1,
 "ocr": {"lang": "ar", "status": "ok", "text": "مخرج الطوارئ\nممنوع الوقوف أمام الباب",
         "mean_confidence": 0.8827,
         "lines": [{"text": "مخرج الطوارئ", "confidence": 0.8333, "box": [87, 89, 270, 126]},
                   {"text": "ممنوع الوقوف أمام الباب", "confidence": 0.9084, "box": [106, 119, 271, 146]}]}}
```
- `decoded_channels`: 1 for `gray8`, 3 (BGR) for RGB565.
- `ocr.lang`: OCR model used. `ocr.detected_lang`: what language ID decided (`auto` only).
- `nlp` (VEO's own NLP, only when OCR status is `ok`; see `docs/nlp.md`):
  - `doc_type: {label, confidence}`: `receipt | menu | sign | medicine | product_label | document | unknown`.
  - `entities: [{type, text, value, line}]`: `PRICE | TOTAL | PERCENT | DATE | EXPIRY | TIME | PHONE | QUANTITY`. `text` is the exact OCR span; `value` is the same span with ASCII digits.
- `ocr.status`:
  - `ok`: `text` is usable.
  - `no_text`: no readable text found. Note this can also mean the text was too small or blurry to even detect; see `docs/testing.md`.
  - `low_quality`: text was found but is unreliable (low confidence, or a line under 13 px tall). `text` is `""`; ask the user to move closer and recapture.
- `ocr.text`: lines joined with `\n`, in reading order (top to bottom; LTR for `en`, RTL for `ar`). Never corrected or edited.
- `ocr.lines[].confidence`: the lowest word confidence in that line. `box` = `[x1, y1, x2, y2]` in frame pixels. Lines are returned for every status, for debugging only; don't speak them when status ≠ `ok`.

Timing (measured on the dev laptop, Apple Silicon, CPU only): 0.5–1.5 s per frame, plus a one-time model load of about 10 s (about 60 s on the very first run while models download).

## `POST /api/v1/ask`
Ask about the **last capture**. JSON body:

| Field | Type | Notes |
|---|---|---|
| `task` | `read` \| `explain` \| `summarize` \| `translate` \| `ask` | required |
| `question` | string ≤ 500 | required for `ask` |
| `answer_lang` | `en` \| `ar` | default `en`. Ignored by `read` (OCR language) and `translate` (always into the *other* language) |
| `frame_id` | string, optional | if given, it must still be the last capture, otherwise 409 `capture_expired` |

Behavior:
- `read` returns the OCR text as-is. **No AI call.**
- If the capture's OCR status is `no_text` or `low_quality`, every task returns a fixed recapture message. **No AI call.**
- `explain` / `summarize` / `translate` / `ask` send **only the OCR text** (never the image), plus earlier Q&A turns on the same capture, to Google Gemini.
- Context lives in memory only. It is replaced by the next capture and expires after `CONTEXT_TTL_S` (600 s). It keeps the last `CONTEXT_MAX_TURNS` (6) Q&A turns for follow-ups.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ask -H 'Content-Type: application/json' \
  -d '{"task": "ask", "question": "How much was the milk?"}'
```
`200` response (real output, SIMULATED receipt frame):
```json
{"frame_id": "98c97b8eb2ea4129b133920074bea39b", "task": "ask",
 "ocr_status": "ok", "ocr_text": "CITY MARKET\nBread 15.00\n...",
 "answer": "The 1 liter of milk was 32.50 EGP.", "answer_lang": "en", "source": "ai",
 "answered": true, "needs_recapture": false, "sensitive": false,
 "unverified_numbers": [], "model": "gemini-3.5-flash"}
```
| Field | Meaning |
|---|---|
| `ocr_text` | What OCR read, kept separate from the interpretation |
| `answer` | Text to show/speak |
| `source` | `ocr` = text as read, `table` = exact calculation from a verified receipt table (no LLM), `extractive` = exact quote found offline when the LLM is unavailable, `ai` = Gemini, `system` = fixed message |
| `answered` | `false` when the answer isn't in the text, the text is unclear, or the capture is unusable |
| `needs_recapture` | `true` only when the picture is the problem (unusable OCR, or the model judged the text garbled/cut off). "Not in the text" is **not** a recapture |
| `sensitive` | Medical/legal/financial content. Show/say that it is not professional advice |
| `unverified_numbers` | Digit runs in the answer that don't appear in the OCR text (Arabic-Indic digits compared as ASCII). Can flag invented numbers; legitimately computed values (counts, sums) also show up |
| `model` | Gemini model that answered (`null` if none was called) |
| `doc_type` | VEO's document type for the capture. `medicine` always sets `sensitive` |
| `faithfulness` | VEO's hallucination check (AI answers only): `{supported, score, unsupported_sentences, cross_lingual, model}`. `cross_lingual: true` means the check is less reliable |
| `answer_id`, `audio_url` | Fetch `audio_url` to get this answer as speech (below) |

Timing: 2–12 s per AI answer when the first model responds. Worst case is about 36 s (3 models × 12 s timeout) before an error.

## `POST /api/v1/command`
Free speech or typed text, e.g. `{"text": "el se3r kam"}`. Optional `answer_lang`; by default VEO answers in the language the user spoke (Arabizi → Arabic). VEO's NLP runs **language ID + intent detection** and returns what to do:

| `action` | Meaning | Client does |
|---|---|---|
| `capture` | "read this" = new picture | take a picture, `POST /frames` |
| `answer` | follow-up handled; `answer` holds an `/ask` response | play `audio_url` |
| `repeat` | replay last answer | play `audio_url` |
| `stop` | stop speaking | stop playback |
| `need_capture` | follow-up but no recent picture | play `message` / `audio_url` |
| `clarify` | intent unclear (confidence < 0.40) or nothing to repeat | play `message` / `audio_url` |
| `out_of_scope` | not a reading task ("set an alarm", "what's the weather") | play `message` / `audio_url` |

Also returned: `text_lang`, `arabizi`, `intent`, `confidence`, `top` (top-3 intents).

## `GET /api/v1/audio/{answer_id}`
The latest answer as speech: **16-bit PCM WAV** (44-byte header + little-endian samples), generated offline with Piper and returned as `audio/wav` with a `Content-Length`.

| Query | Default | Allowed |
|---|---|---|
| `sample_rate` | 16000 | 16000, 22050, 44100, 48000 |
| `channels` | 1 | 1, 2 (stereo = same signal on both sides) |

- Only the **latest** answer of the live capture has audio. Older ids return 404 `audio_not_found`.
- **Repeat** = fetch the same URL again. The last rendered WAV is cached in memory, so a repeat is byte-identical and instant.
- Size: about 32 KB per second of speech at 16 kHz mono, about 176 KB/s at 44.1 kHz stereo (measured: 10.3 s of Arabic = 328 KB / 1.78 MB).
- Timing (dev laptop): 0.05–0.7 s for a 3–10 s answer, plus about 0.5 s to load each voice the first time.
- Audio is built in memory and never written to disk.

```bash
curl -o answer.wav "http://127.0.0.1:8000/api/v1/audio/<answer_id>?sample_rate=16000&channels=1"
```

## Errors
Every error body has the shape `{"error": {"code": "<code>", "message": "<text>"}}`.

| HTTP | code | When |
|---|---|---|
| 400 | `empty_body` | body has 0 bytes |
| 400 | `size_mismatch` | body length ≠ width × height × bpp |
| 413 | `payload_too_large` | body > `MAX_FRAME_BYTES` (default 614,400). Checked against Content-Length and while streaming (chunked uploads too) |
| 422 | `invalid_dimensions` | width/height outside the allowed range |
| 422 | `invalid_request` | missing/non-integer param or unknown `format`/`lang` |
| 500 | `ocr_failed` | the OCR engine raised an error (frame was valid) |
| 409 | `no_capture` | `/ask` with no capture in the last `CONTEXT_TTL_S` |
| 409 | `capture_expired` | `/ask` with a `frame_id` that is no longer the last capture |
| 422 | `missing_question` | `task=ask` with an empty question |
| 429 | `ai_quota_exceeded` | every model refused with 429 (rate limit / daily quota) |
| 502 | `ai_unavailable` | every model failed (overloaded, timeout, network) or the key was rejected |
| 502 | `ai_bad_response` | model reply wasn't the expected JSON |
| 503 | `ai_not_configured` | `AI_API_KEY` missing (`read` still works) |
| 422 | `missing_text` | `/command` with empty text |
| 404 | `audio_not_found` | answer id isn't the latest answer, or the capture expired |
| 422 | `invalid_audio_format` | unsupported `sample_rate`/`channels` |
| 422 | `tts_bad_text` | answer text empty or longer than `TTS_MAX_CHARS` |
| 503 | `tts_not_ready` | Piper voice files not installed (see README) |

## Timeouts
- Gemini: `AI_TIMEOUT_S` (12 s) per model attempt, with no hidden SDK retries.
- Upload: no timeout beyond uvicorn defaults. To be set when ESP32 upload timing is measured.
