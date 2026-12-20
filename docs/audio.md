# Audio

## Voices (updated 2026-12-17)
- Each language has an engine setting (`TTS_EN_ENGINE`, `TTS_AR_ENGINE`):
  - `edge` (default): Microsoft neural voice through the **edge-tts** Python library. English `en-US-AvaNeural`, Arabic `ar-EG-SalmaNeural` (Egyptian).
  - `piper`: offline Piper only (the setup described below).
- **Fallback:** if the online voice fails for any reason (no internet, an error, or no audio within `TTS_ONLINE_TIMEOUT_S` = 5 s), Piper speaks instead and a warning is logged. VEO keeps talking offline.
- edge-tts returns MP3 (24 kHz mono). It is decoded to 16-bit PCM (macOS `afconvert`, otherwise `ffmpeg`) and goes through the same `to_wav()` as Piper. The WAV the ESP32 gets is the same format as before. The MP3 only exists in a temp folder that is deleted right away.
- The same speech-only text cleanup (below) is applied for both engines.
- **edge-tts is unofficial:** it uses the service behind Edge's "read aloud". No key, no cost, no SLA. It can break or be blocked without notice. The text of every answer is sent to Microsoft.
- **Official option, not implemented:** Azure AI Speech offers the same neural voices (including `ar-EG-SalmaNeural` and `en-US-AvaNeural`) with a key, an SLA and a free monthly tier. Switching would only change `edge_speak()` in `tts_service.py`.
- Clarity (Whisper) and the timeout rate are in `docs/testing.md`.

## What exists now (Phase 4, laptop only)
**Verified on the dev laptop, 2026-11-12:**
- The backend turns every answer into speech with **Piper** (offline: no network, no API quota, text never leaves the laptop).
  - English voice `en_US-lessac-medium`; Arabic voice `ar_JO-kareem-medium`, the only Arabic voice Piper offers.
  - Piper outputs 22,050 Hz mono 16-bit, which is resampled with soxr to the requested rate.
- Output: 16-bit PCM WAV, 16 kHz mono by default; 22.05/44.1/48 kHz and mono/stereo on request (`docs/api.md`).
- Before speaking, the backend adjusts the text for listening only. The displayed/JSON answer is unchanged.
  - `20/01/2027` → "20, 01, 2027" (otherwise read as "slash").
  - Line breaks become pauses.
  - **Arabic:** `٪`/`%` → "بالمئة" and the decimal separator `٫` → `.`. Piper's Arabic voice silently dropped both: "٢٠٪" was spoken as "twenty", and "١٢٫٥" as "twelve five". Fixed and verified at the phoneme level.
- Synthesis is calmer and 15 % slower than Piper's defaults, which measurably improved number clarity (`docs/testing.md`).

## Format choice for the ESP32 (UNVERIFIED, no hardware yet)
| Option | Bytes/s | Notes |
|---|---|---|
| 16 kHz mono (default) | 32,000 | Smallest over Wi-Fi. ESP32 must upsample + duplicate to 44.1 kHz stereo before A2DP |
| 44.1 kHz stereo | 176,400 | What A2DP sources usually feed the SBC encoder. No conversion on the ESP32, but 5.5× more Wi-Fi traffic while Bluetooth is active |

- **Assumption, unverified:** the ESP32 A2DP source library needs 44.1 kHz 16-bit stereo frames. Check this against the actual library in Phase 9.
- A 10 s answer is 328 KB at 16 kHz mono, far more than the ESP32's free RAM without PSRAM. **The firmware must stream** (HTTP chunks → small ring buffer → A2DP callback), not download the whole WAV first. The WAV has a fixed 44-byte header, so streaming is simple.
- Wi-Fi + Classic Bluetooth on one radio (coexistence) at these data rates is **unverified** (CLAUDE.md audio feasibility gate).

## Companion web app audio (Phase 5)
- Plays the backend WAV (`audio_url`) with Play / Stop / Repeat. **Verified** in Chromium (Playwright) for EN and AR.
- Does not use the browser's own `speechSynthesis`: the backend voice is the same audio the ESP32 will get.
- Mic button: one-shot `SpeechRecognition` (`en-US` / `ar-EG`), where the browser supports it. Typing always works. **Unverified:** not exercised in the automated run, and not tested on a phone or with earbuds. In Chrome, voice is processed by Google's servers.

## Not done / not verified
- The online voices have not been checked by a native speaker. Whisper mishears Salma's Egyptian "١٥ جنيه" (`docs/testing.md`); a human listening test is needed.
- Nothing has played through earbuds yet (Phase 9).
- Voice input (earbud mic / HFP) not started.
- No human listening test yet. Intelligibility was checked with Whisper as a stand-in listener.
