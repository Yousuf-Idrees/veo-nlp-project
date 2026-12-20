# VEO — Claude Code Project Guide

Wearable AI visual assistant: ESP32 + OV7670 camera on glasses → Wi-Fi → laptop backend (OCR + AI + TTS) → audio back to ESP32 → ESP32 Bluetooth → user's earbuds.
**Core UX:** user looks at something, asks VEO to read/explain it, hears the result in their earbuds.
Full original spec: `docs/spec.md` (this file overrides it where they differ).

## Current Status
- Hardware NOT ordered yet. Owner decision: **build software first**, hardware later.
- Selected (from listings, unverified): ESP32 Espressif 30-pin (likely DevKit V1 / WROOM-32, no PSRAM), OV7670 18-pin (likely no FIFO), TP4056 USB-C with protection (DW01 + 8205A, 1 A), LiPo 603048 3.7 V 1000 mAh.

## Golden Rules
1. Real working product, no mockups. Never fake AI responses or claim unimplemented features work.
2. Never invent pinouts, GPIOs, voltages, or driver support. Separate **confirmed facts** from **assumptions** in every doc.
3. One phase at a time. Validate its completion criterion before starting the next. Never generate the whole app in one step.
4. No unnecessary tech: no DB, vector DB, RAG, agent framework, or orchestration unless a concrete feature needs it. Use pretrained models for heavy tasks (OCR, LLM, TTS, NLI). **Owner decision (2026-11-13): VEO is an NLP project, so small NLP models trained on our own labelled EN/AR data are allowed** (intent, language ID, document type). Every trained or rule-based NLP component must have a held-out test set and reported metrics in `docs/testing.md`.
5. Never report success (capture, upload, OCR, AI, audio) unless the operation actually succeeded.
6. Don't silently replace selected hardware. If infeasible, show evidence + smallest change first.
7. Run available tests before claiming something works. Say clearly what is software-simulated vs needs physical hardware.
8. Never document an unverified capability as confirmed.

## Test Images (until camera arrives)
- Use **stand-in images**: real photos of printed EN/AR text, degraded to OV7670 quality (160×120 RGB565-like, 320×240 grayscale). Store in `backend/app/tests/fixtures/` with a ground-truth `.txt` per image.
- Label all results from them **SIMULATED**. MVP is only done after re-testing on real OV7670 captures.

## Architecture
- **Firmware (ESP32):** camera init, on-demand single-frame capture, Wi-Fi HTTP upload, receive audio, stream to earbuds over Bluetooth (A2DP source). No OCR/LLM on device. Written in C++ (Arduino/PlatformIO), not Python.
- **Backend (laptop; Python, FastAPI, Uvicorn, OpenCV, PaddleOCR, Pydantic):** `/api/v1`, upload → validate → decode → preprocess → OCR → AI → TTS audio → structured JSON + audio.
- **Companion web app (React + TS, EN/AR with RTL):** dev/test UI and settings: status, upload/capture, OCR/AI display, question input, play audio. Not required for audio output.
- **Audio (owner decision):** ESP32's own Bluetooth connects directly to the earbuds. Needs original ESP32 (Classic BT); S3/C3 are BLE-only and cannot do this.
- **Audio feasibility gate (unverified, test when hardware arrives):** (1) A2DP source works with the exact board + earbuds; (2) Wi-Fi + Classic BT + camera fit in RAM without PSRAM and don't brown out; (3) earbud mic → ESP32 (HFP) is much harder than playback. Input fallback: button, laptop/phone mic, or text.
- AI provider logic sits behind a swappable interface. Don't call expensive models when OCR + simple logic suffice.

## Hardware Rules
- OV7670: parallel data + SCCB control (NOT SPI). No JPEG; raw RGB565/YUV. Don't assume OV2640 drivers work. Start at QQVGA 160×120; try 320×240 grayscale (~77 KB) next. 320×240 RGB565 (~154 KB) likely won't fit without PSRAM.
- Power: TP4056 OUT is raw battery voltage (3.0–4.2 V). Use a boost converter to 5 V (VIN) or buck-boost to 3.3 V. No load-sharing: don't run the device while charging. Lower charge current to ~500 mA (change R_PROG). Multimeter-test before connecting ESP32/camera. Supervise early charging. No runtime claims until measured.
- Raw frames are not JPEG/PNG: send width, height, pixel format with every frame.

## Phases (software first)
Now (no hardware needed):
1. Backend skeleton + image upload endpoint (validates width/height/format, decodes raw RGB565/grayscale)
2. OCR (EN + AR) on stand-in images, accuracy measured per condition
3. AI interpretation (explain, summarize, translate, Q&A, follow-ups on last capture)
4. TTS audio generation (EN + AR) in an ESP32-friendly format (PCM WAV)
5. Companion web app: full image → answer → audio flow on the laptop
6. Firmware written to compile (`pio run`), clearly marked UNTESTED ON HARDWARE

When hardware arrives:
7. Hardware validation (esptool chip/PSRAM check, wiring table, power path)
8. Real camera capture → backend; re-run OCR tests on real images
9. ESP32 → earbuds playback (tone first, then backend audio), then voice input
10. Battery-powered operation
11. Wearable prototype

## Behavior Requirements
- Capture only on user request. No background upload. No permanent image/audio storage by default.
- Secrets in `backend/.env` only (never firmware/frontend). Validate all inputs. HTTPS in production. Don't expose dev server publicly.
- Avoid logging image content, OCR text, or conversations.
- Never invent missing words/numbers. Distinguish "no text" from "text too blurry". Ask for recapture when unclear.
- Preserve numbers, dates, names, amounts exactly. Separate OCR text from AI interpretation.
- Medical/legal/financial: state uncertainty, never present as authoritative.
- Spoken answers short by default; offer full read-out on request. User can stop/repeat.
- Conversation context: temporary, last capture only. "Read this" = new capture; "what does paragraph 2 mean" = reuse capture. Ask a short clarification if unsure.

## Code Style
- Minimal, clean, modular code. Small files, clear names, no speculative abstractions.
- Firmware modules: camera, capture, network, audio, config. Bounded retries, timeouts, no uncontrolled allocation.
- Backend: `app/{main.py, api/, services/{image_processing, ocr_service, ai_service, tts_service, conversation_service}.py, schemas/, core/, tests/}`.
- Explain important files and design decisions briefly. Give exact commands.

## Repo Structure
```
veo/
├── CLAUDE.md
├── .claude/    (skills, hooks, settings.json)
├── backend/    (app/, requirements.txt, .env.example)
├── frontend/   (src/{components,pages,services,hooks,types,i18n})
├── firmware/   (platformio.ini, src/)
├── docs/       (spec, architecture, hardware, wiring, api, audio, testing)
└── README.md
```
Don't create folders before the feature exists.

## Commands (fill in as verified)
- Backend (verified 2026-11-12, Python 3.12): `cd backend && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt` · `uvicorn app.main:app --reload` · `pytest -q` (offline) · `pytest -m live -s` (real Gemini, uses quota) · voices: `SSL_CERT_FILE=$(python -m certifi) python -m piper.download_voices --download-dir ~/.cache/veo/piper en_US-lessac-medium ar_JO-kareem-medium` · `python -m scripts.eval_tts` (needs requirements-dev.txt) · `python -m scripts.eval_nlp all` (NLP metrics) · `python -m scripts.make_doctype_data` (regenerate doc-type training set) · `python -m scripts.make_massive_data` / `make_cord_data` (needs pyarrow) / `make_receipt_data` (rebuild real-dataset files; credits in `app/nlp/data/ATTRIBUTION.md`)
- Frontend (verified 2026-11-12, Node 20.20): `cd frontend && npm install` · `npm run dev` (http://localhost:5173, proxies /api to :8000) · `npm test` · `npm run build` · `npm run lint`
- Firmware (build verified 2026-11-12; PlatformIO in `~/.platformio/penv`, add `~/.platformio/penv/bin` to PATH): `cd firmware && pio run` · `pio run -t upload` · `pio device monitor`. Config: copy `src/config/config.example.h` → `config.h` (gitignored)

## Docs to Maintain
README (purpose, architecture, setup, env vars, how to test, limitations, done/not done) plus `docs/nlp.md` (the NLP core: methods, data, metrics), `docs/hardware.md`, `docs/wiring.md`, `docs/audio.md`, `docs/api.md`, `docs/testing.md`.

## MVP Acceptance (all on real hardware)
ESP32 init → real OV7670 capture → correct decode → Wi-Fi upload → OCR on real images → relevant AI answers → TTS audio → playback through earbuds via ESP32 Bluetooth → voice/button input or documented fallback → follow-ups → clear errors at every stage → battery-powered run → no exposed secrets → reproducible setup docs.

## Out of Scope Until Core Works
Dedicated glasses mic/speaker hardware, custom PCB, better camera, video streaming, object/scene recognition, long-term memory, offline AI, custom frame, model fine-tuning.
