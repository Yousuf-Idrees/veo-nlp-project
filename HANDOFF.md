# VEO: hardware handoff

Hi! The **software is done and tested on a laptop**. The **hardware part has never been run**: the ESP32 firmware compiles, but it hasn't touched a real board. Your job is phases 7–11 below.

## 1. Read first (10 minutes)
- `README.md`: what VEO is, setup commands
- `docs/hardware.md`: parts, **confirmed facts vs assumptions**, bring-up order
- `docs/wiring.md`: ESP32 ↔ OV7670 pin table (**proposed, untested**)
- `docs/audio.md`: what the ESP32 must do with the answer audio (stream it; it won't fit in RAM)
- `docs/api.md`: the HTTP API the ESP32 talks to

## 2. Set up the laptop side
```bash
# backend (Python 3.12)
cd backend && python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add your own Google Gemini key as AI_API_KEY
SSL_CERT_FILE=$(python -m certifi) python -m piper.download_voices \
  --download-dir ~/.cache/veo/piper en_US-lessac-medium ar_JO-kareem-medium
pytest -q                       # expect: all pass
uvicorn app.main:app --host 0.0.0.0 --port 8000   # trusted Wi-Fi only

# web app (Node 20.19+), optional but useful for testing
cd frontend && npm install && npm run dev       # http://localhost:5173
```
The first runs download models (OCR ~225 MB, NLI ~550 MB, QA ~2.1 GB, voices ~125 MB).

## 3. Flash the ESP32
```bash
python3.12 -m venv ~/.platformio/penv && ~/.platformio/penv/bin/pip install platformio
export PATH="$HOME/.platformio/penv/bin:$PATH"
cd firmware
cp src/config/config.example.h src/config/config.h   # Wi-Fi + laptop IP (never commit)
pio run && pio run -t upload && pio device monitor   # 115200 baud
```
Press **BOOT** (or type `c`) to capture → the serial log shows the upload and OCR result.

## 4. Your phases (in order, one at a time)
| Phase | Goal | Done when |
|---|---|---|
| 7 | Verify the board + wiring + power | `esptool.py chip_id` matches; boot log shows `[chip] … psram` and `[camera] OK: OV7670 detected` |
| 8 | Real camera → backend | A real frame uploads, decodes and is readable. **Re-run the OCR evaluation on real photos** (all current results are SIMULATED) |
| 9 | ESP32 → earbuds (Bluetooth A2DP) | Test tone first, then backend audio. Biggest risk: Wi-Fi + Bluetooth + camera RAM without PSRAM |
| 10 | Battery power | Measured current (idle / capture / upload / audio); no brownouts |
| 11 | Wearable prototype | Worn, captures, answer heard in earbuds |

## 5. Unknowns to check (from `docs/hardware.md`)
- Exact board (WROOM vs WROVER, PSRAM, 4 MB flash?)
- OV7670 module pinout (18-pin, no FIFO?) and 3.3 V supply
- RGB565 byte order (`rgb565_be` assumed; the gray mode default isn't affected)
- Enough RAM for a 320×240 gray frame + Wi-Fi (fallback: 160×120 RGB565 in `config.h`)
- Power path: TP4056 OUT → boost to 5 V → VIN. **Never connect the battery straight to the 3V3 pin. Multimeter first.**

## Rules of the project
See `CLAUDE.md`: never fake results, separate confirmed facts from assumptions, one phase at a time, no secrets in firmware.
