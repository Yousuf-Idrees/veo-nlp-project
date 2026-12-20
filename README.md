# VEO 👓 — AI glasses that read & translate the world aloud

**An offline-first wearable visual assistant for blind and low-vision users.** Point the glasses at any text — a sign, a document, a label — and VEO reads it aloud in your earbuds and translates English into **Egyptian Arabic** on the fly.

`FastAPI` · `PyTorch` · `Transformers` · `PaddleOCR` · `React` · `ESP32`

- 📹 **Demo video:** [`VEO_Motion_Graphics_v2.mp4`](VEO_Motion_Graphics_v2.mp4)
- 🧠 **Our fine-tuned translator (Hugging Face):** [`Yousuf-Idrees-135/veo-marian-en-arz`](https://huggingface.co/Yousuf-Idrees-135/veo-marian-en-arz) — MarianMT fine-tuned on an Egyptian-Arabic parallel corpus; it downloads automatically on first run.
- 📄 **Full write-up:** [`VEO_PROJECT_EXPLAINED.pdf`](VEO_PROJECT_EXPLAINED.pdf) · NLP details in [`docs/nlp.md`](docs/nlp.md)

**How it works:** glasses (ESP32 + OV7670 camera) → Wi-Fi/Bluetooth → laptop backend (OCR → NLP/AI → text-to-speech) → audio back to the earbuds.

**The NLP core (what makes this more than a wrapper):** a from-scratch fine-tuned EN→Egyptian-Arabic translator with safety guards (it refuses to speak medicine doses or clock times, and drops any line where a number changed), plus language ID (incl. Arabizi), intent detection, key-info extraction, a hallucination/faithfulness check, and offline QA — all measured on held-out sets (MASSIVE, CORD-v2, ARCD). See [`docs/nlp.md`](docs/nlp.md).

**Team:** Yousuf Idrees, Hany Yasser, Marawan Khaled.

---

## Status
| Phase | State |
|---|---|
| 1. Backend skeleton + raw frame upload/decode | **Done (SIMULATED)**: tests pass on stand-in images |
| 2. OCR (EN + AR) | **Done (SIMULATED)**: PaddleOCR; at 320×240 gray, 8/10 fixtures `ok` (6 exact, 1 bad `ok` on an Arabic number), see `docs/testing.md` |
| 3. AI interpretation (Gemini) | **Done (SIMULATED frames, real Gemini)**: read/explain/summarize/translate/ask + follow-ups. 2 live checks unverified (quota), see `docs/testing.md` |
| 4. Speech output (TTS, EN + AR) | **Done (laptop)**: PCM WAV. Since 2026-12-17: online Microsoft voices (Ava EN, Egyptian Salma AR, via edge-tts), with offline Piper as automatic fallback. Whisper CER: Piper EN 0.024 / AR 0.049; Ava 0.002 / Salma 0.114 (`docs/testing.md`). Not played on hardware yet |
| 5. Companion web app (EN/AR, RTL) | **Done (laptop, SIMULATED pictures)**: picture → OCR → read/ask → answer → audio, checked in a real browser. AI answer in the browser not yet seen (Gemini quota/outage that day) |
| **NLP features** | **Done (measured)**: language ID incl. Arabizi, intent detection, key-info extraction, document type, hallucination check. See `docs/nlp.md` |
| **NLP on real datasets** | **Done (measured)**: out-of-scope detection (MASSIVE), receipt understanding with exact answers (CRF on CORD-v2), offline question answering (evaluated on ARCD). See `docs/nlp.md` |
| 6. ESP32 firmware | **Compiles (`pio run` OK). UNTESTED ON HARDWARE.** Capture → send over Bluetooth (default) or Wi-Fi → OCR status. No earbud audio yet (Phase 9) |
| 7–11. Hardware phases | Hardware not ordered |

Nothing has been tested on real hardware yet.

## Backend setup (Python 3.12)
```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill in values
# offline Piper voices = fallback when the online voice fails (~120 MB, once;
# the certifi part fixes python.org-Python SSL on macOS)
SSL_CERT_FILE=$(python -m certifi) python -m piper.download_voices \
  --download-dir ~/.cache/veo/piper en_US-lessac-medium ar_JO-kareem-medium
uvicorn app.main:app --reload   # http://127.0.0.1:8000, docs at /docs
pytest -q                       # 112 offline tests, ~12 s
pytest -m live -s               # real Gemini calls (uses API quota)
python -m scripts.eval_nlp all  # NLP scores on held-out test sets
python -m scripts.eval_ocr      # OCR accuracy per condition
```
The first offline-QA fallback downloads a ~2.1 GB QA model, and the first NLP hallucination check downloads a ~550 MB NLI model to `~/.cache/huggingface`. The first OCR run downloads about 225 MB of PaddleOCR models to `~/.paddlex` (needs internet once). VEO's own fine-tuned EN→Egyptian-Arabic translator (~300 MB) downloads from Hugging Face on first translate (`MT_MODEL_ID`, default `Yousuf-Idrees-135/veo-marian-en-arz`); set `MT_MODEL_DIR` to a local folder to use an offline copy instead.
uvicorn listens on 127.0.0.1 only by default. Once the ESP32 needs to reach the laptop, use `--host 0.0.0.0` on a trusted LAN only, and never expose it publicly.

## Companion web app (Node 20.19+)
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (backend must be running on :8000)
npm test           # unit tests
npm run build      # type-check + production build
```
- The dev server forwards `/api` to the backend (`VEO_BACKEND=http://host:port` to change it). The browser never holds any key.
- Pictures (file or laptop camera) are shrunk **in the browser** to an OV7670-like raw frame (320×240 gray by default) and sent the same way the glasses will. Results are SIMULATED.
- The ESP32 is shown as "not connected" and "Capture from glasses" is disabled until the hardware exists.

## Firmware (ESP32, PlatformIO) — UNTESTED ON HARDWARE
```bash
# once: PlatformIO Core in its own venv (first build downloads ~2 GB of ESP32 tools, ~30 min)
python3.12 -m venv ~/.platformio/penv && ~/.platformio/penv/bin/pip install platformio
export PATH="$HOME/.platformio/penv/bin:$PATH"

cd firmware
cp src/config/config.example.h src/config/config.h   # Wi-Fi + laptop IP (gitignored)
pio run                    # build
pio run -t upload          # flash (needs the board on USB)
pio device monitor         # serial log, 115200 baud
```
- **Picture link = Bluetooth (default, `IMAGE_LINK_BLUETOOTH 1` in `config.h`).** The ESP32 appears as **"VEO-Glasses"**. Pair it with the laptop once (system Bluetooth settings), start the backend (`uvicorn app.main:app`), then:
  ```bash
  cd backend && source .venv/bin/activate
  python -m scripts.bt_receiver --list                        # find the port, e.g. /dev/cu.VEO-Glasses (macOS) or COM7 (Windows)
  python -m scripts.bt_receiver --port /dev/cu.VEO-Glasses    # add --save pics/ to also keep PNGs for debugging
  ```
  Press Enter in that terminal, or BOOT on the board, to take a picture. The packet format is in `firmware/src/bluetooth/bt_link.h`. Each picture is checked (size + CRC-32), then sent to `/api/v1/frames`, and the OCR status goes back to the glasses.
- **Picture link = Wi-Fi (`IMAGE_LINK_BLUETOOTH 0`).** Fill in Wi-Fi + laptop IP in `config.h`. The backend must listen on the LAN: `uvicorn app.main:app --host 0.0.0.0 --port 8000` (trusted network only).
- Camera pins are the same for both links (`firmware/src/config/pins.h`).
- Press the board's **BOOT** button (or type `c` in the monitor) to capture and send one frame. `l` switches en/ar, `i` prints status.
- Wiring: `docs/wiring.md`. Parts, confirmed vs assumed: `docs/hardware.md`.

## Environment variables (`backend/.env`)
| Var | Default | Used by |
|---|---|---|
| `AI_API_KEY` | none | Gemini. Without it, `read` works and AI tasks return 503 |
| `AI_MODELS` | `gemini-3.5-flash,gemini-3.5-flash-lite,gemini-3.8-flash` | tried in order |
| `AI_TIMEOUT_S` | 12 | per model attempt |
| `TTS_EN_ENGINE` / `TTS_AR_ENGINE` | `edge` / `edge` | `edge` = online Microsoft voice, Piper fallback; `piper` = offline only |
| `TTS_EN_EDGE_VOICE` / `TTS_AR_EDGE_VOICE` | `en-US-AvaNeural` / `ar-EG-SalmaNeural` | online voices |
| `TTS_ONLINE_TIMEOUT_S` | 5 | slower than this → Piper |
| `TTS_VOICE_DIR` | `~/.cache/veo/piper` | Piper voice files |
| `TTS_VOICE_EN` / `TTS_VOICE_AR` | `en_US-lessac-medium` / `ar_JO-kareem-medium` | offline Piper voices (fallback) |
| `TTS_MAX_CHARS` | 3000 | longest text spoken in one go |
| `CONTEXT_TTL_S` | 600 | last-capture context lifetime |
| `CONTEXT_MAX_TURNS` | 6 | follow-up history kept |
| `MAX_FRAME_WIDTH` | 640 | frame upload |
| `MAX_FRAME_HEIGHT` | 480 | frame upload |
| `MAX_FRAME_BYTES` | 614400 | frame upload |
| `MT_MODEL_ID` | `Yousuf-Idrees-135/veo-marian-en-arz` | VEO's fine-tuned EN→Egyptian translator (from Hugging Face) |
| `MT_MODEL_DIR` | none | local model folder; overrides `MT_MODEL_ID` when set |

## Backend layout
- `app/main.py`: app + error handlers
- `app/api/v1.py`: `/api/v1/health`, `/api/v1/frames`, `/api/v1/ask`, `/api/v1/command`, `/api/v1/audio/{id}`
- `app/services/image_processing.py`: validates and decodes raw `gray8` / `rgb565_be` / `rgb565_le`
- `app/services/ocr_service.py`: PaddleOCR (en/ar), line ordering, `ok` / `no_text` / `low_quality`
- `app/services/ai_service.py`: tasks, prompt rules, when to skip the model, number check
- `app/services/gemini_provider.py`: the only Google-specific code (model fallback, timeouts)
- `app/services/conversation_service.py`: last capture + recent Q&A, memory only
- `app/nlp/`: **VEO's own NLP** (language ID, intent, extraction, document type, hallucination check) + labelled datasets in `app/nlp/data/`
- `scripts/eval_nlp.py`: NLP evaluation on held-out test sets (accuracy, F1, confusion matrices, baselines)
- `app/services/tts_service.py`: speech (online edge-tts voice → offline Piper fallback), speech-only text cleanup, WAV output
- `scripts/eval_ocr.py`: measures CER per fixture and resolution
- `scripts/eval_tts.py`: speech → Whisper → CER (dev only, `requirements-dev.txt`)
- `app/schemas/frame.py`: pixel formats and response models
- `app/core/`: settings, structured errors

Frontend: `frontend/src/{components,pages,services,hooks,types,i18n}`. `services/frame.ts` converts pictures to raw frames; `i18n/strings.ts` holds all EN/AR text.

**NLP (the core of the project): `docs/nlp.md`.** API details: `docs/api.md`. Tests: `docs/testing.md`. Audio: `docs/audio.md`.

## Limitations
- Frames are decoded, OCR'd and then discarded. There is no AI/TTS yet and no frame storage.
- OCR is only measured on synthetic images. 160×120 is mostly too small to read; 320×240 gray works much better. Known OCR failures are listed in `docs/testing.md`.
- NLP datasets are small and written by one author. Real users will score lower (`docs/nlp.md`).
- **Privacy: for explain/summarize/translate/ask, the OCR text and your question are sent to Google Gemini.** Images are never sent, and `read` stays on the laptop. Check Google's current Gemini API terms, especially for the free tier, before reading private documents.
- The web app is a dev/test tool on the laptop. It has no login and must not be exposed beyond your own machine/LAN.
- Voice input in the web app uses the browser's speech service (Chrome sends audio to Google). It has not been tested on a phone or with earbuds.
- Speech uses Microsoft neural voices through **edge-tts, an unofficial library** that calls the voice service behind Microsoft Edge's "read aloud". It needs internet, **sends the answer text to Microsoft**, has no SLA, and could stop working at any time. VEO then falls back to offline Piper (whose Arabic voice has an accent: "خ" sounds like "ك"). The official route to the same voices is **Azure AI Speech** (paid, needs an Azure key); it is not implemented. Neither voice has been checked by a native speaker yet.
- The firmware has never run on a real board. Pins, RAM fit, and RGB565 byte order are assumptions (`docs/hardware.md`).
- The Bluetooth picture link was tested only in simulation: a virtual serial port fed real test pictures into `bt_receiver.py` and the real backend. It has not run over a real Bluetooth radio yet. Unknowns:
  - free RAM after the camera and Bluetooth start (the boot log prints it);
  - transfer speed;
  - whether the laptop shows the ESP32 as a serial port (needs Classic Bluetooth SPP);
  - whether Bluetooth pictures and Bluetooth earbud audio can run together (Phase 9).
- Audio has not been played on the ESP32 or earbuds yet. Answers must be streamed to the ESP32 (`docs/audio.md`).
- The Gemini free tier allows only about 20 requests/day per model, and models were often overloaded during testing.
- RGB565 byte order from the real camera/firmware is unknown, so the sender must state it.
- No auth/HTTPS yet. Run on a trusted local network only.
