---
name: embedded-esp32
description: Use for ESP32 firmware, OV7670 camera capture, GPIO/pin mapping, PlatformIO config, or Wi-Fi image upload in VEO.
---

# Embedded ESP32 + OV7670

## Before any firmware
1. Confirm exact ESP32 board (variant, RAM, PSRAM yes/no, flash, usable GPIOs, strapping pins, programming interface).
2. Confirm exact OV7670 module (FIFO or not, pinout, 3.3 V logic, XCLK source).
3. Confirm a driver that supports OV7670 on this board. Never assume OV2640 drivers work.
4. Write the wiring table to `docs/wiring.md` before coding.

## Facts
- OV7670 = parallel data (D0-D7, PCLK, VSYNC, HREF, XCLK) + SCCB control. Never SPI for image data.
- Output is raw (RGB565/YUV), not JPEG. Send width, height, pixel format with every frame.
- Start at QQVGA 160x120. Raise only after reliable capture. Check frame size vs free RAM.
- Avoid strapping pins (0, 2, 5, 12, 15) and flash pins (6-11) for camera lines. GPIO 34-39 are input-only.

## Bluetooth audio to earbuds (direct from ESP32)
- Needs original ESP32 (Classic BT). Check chip is not S3/C3.
- Playback: A2DP source (ESP-IDF Bluedroid, or Arduino ESP32-A2DP library). Backend sends TTS audio over Wi-Fi; ESP32 streams PCM to earbuds. Pair by earbud name/address.
- Earbud mic via HFP is unverified and hard; plan fallbacks (laptop/phone mic, button).
- No PSRAM: Wi-Fi + Classic BT + camera compete for RAM. Test them together early; capture and free buffers before starting audio. Watch brownouts (battery regulator must handle the peaks).
- Prove in isolation first: pair, play a test tone, then a backend-generated clip.
- Add `firmware/src/audio/` module only when this phase starts.

## Structure
`firmware/src/{main.cpp, camera/, capture/, network/, config/}`

## Rules
- On-demand single-frame capture only. No streaming.
- Validate buffer before sending. Fixed-size buffers, no uncontrolled malloc.
- HTTP upload: binary body + metadata, timeout, bounded retries, check status codes.
- Report readiness truthfully. Return explicit status codes.
- No API keys in firmware. Wi-Fi credentials in gitignored `config.h` (+ `config.example.h`).

## Commands
`pio run` · `pio run -t upload` · `pio device monitor`

## Done when
A real OV7670 frame is captured, sent, and decoded into a viewable image on a computer.
