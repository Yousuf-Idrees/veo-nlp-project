# Hardware

**Status (2026-11-12): hardware NOT ordered/received. Nothing measured. Firmware compiles only.**

Selected from listings: ESP32 Espressif 30-pin board, OV7670 18-pin camera, TP4056 USB-C charger with protection (DW01 + 8205A, 1 A), LiPo 603048 3.7 V 1000 mAh.

## Confirmed

### Camera driver: Espressif `esp32-camera` in the PlatformIO Arduino framework
Checked on 2026-11-12 against `framework-arduinoespressif32-esp32-libs` 3.3.12 (platform `espressif32@8.0.0`):
- ESP32 build config `sdkconfig` has **`CONFIG_OV7670_SUPPORT=y`**.
- `libespressif__esp32-camera.a` contains a compiled **`ov7670.c.obj`** with `esp32_camera_ov7670_detect`, `esp32_camera_ov7670_init`, and register tables `ov7670_fmt_rgb565` and `ov7670_fmt_yuv422`.
- The library contains `ll_cam_dma_filter_grayscale`: **GRAYSCALE** is produced by running the sensor in YUV422 and keeping the Y (brightness) bytes.
- `sensor.h`: `OV7670_PID = 0x76`, SCCB address `0x21`.
- Upstream `sensors/ov7670.c` (Espressif GitHub, master, read 2026-11-12):
  - frame sizes **VGA, QVGA, QQVGA only** (others return -1)
  - RGB565 → `ov7670_fmt_rgb565`; YUV422/GRAYSCALE → `ov7670_fmt_yuv422`
  - comment: register timing assumes a **12 MHz** clock (firmware uses 12 MHz)
  - brightness/contrast/saturation setters are "not supported"
  - The framework's copy may be an older version than master; its compiled symbols match.
- **No JPEG** from the OV7670. Frames are raw.

### Firmware build
- `pio run` succeeds for `board = esp32dev` in both frame modes (2026-11-12). Static RAM 60,864 B (18.6 %); flash 1,245,541 B (39.6 % of a 3 MB app partition).
- With the default partition table the app was **95 %** of its 1.3 MB slot, so `huge_app.csv` is used.

### General ESP32 facts (Espressif datasheet; not measured on our unit)
- Strapping pins 0/2/5/12/15; flash pins 6–11; input-only 34–39 (no pull-ups). See `docs/wiring.md`.
- Original ESP32 has Classic Bluetooth (needed for A2DP to earbuds). ESP32-S3/C3 do not.

## Assumptions (verify when parts arrive, in this order)
1. **Board** is ESP32-WROOM-32 DevKit V1, original ESP32, **no PSRAM**, **4 MB flash**. Check:
   - `esptool.py --port <port> chip_id` and `flash_id`
   - the firmware's boot line `[chip] ESP32 rev …, flash … B, psram … B`
   - If flash is < 4 MB, `huge_app.csv` won't fit; switch partitions.
2. **Camera module** is the 18-pin **no-FIFO** OV7670 with 3.3 V logic and onboard regulators (see `docs/wiring.md`).
3. **RAM is enough without PSRAM**:
   - 320×240 gray frame buffer (76,800 B) in internal DRAM + camera DMA (≤ 32 KB) + Wi-Fi stack.
   - The firmware prints free heap and largest block before init. If init fails with a memory error, use `FRAME_MODE_QVGA_GRAY 0` (160×120 RGB565, 38,400 B).
4. **RGB565 byte order** from the driver is high-byte-first (`rgb565_be`). If colors look wrong in the backend, switch to `rgb565_le` (gray mode is unaffected).
5. **Camera + Wi-Fi + Classic Bluetooth together** fit in RAM and don't brown out. This is completely unverified and the biggest risk (CLAUDE.md audio feasibility gate, Phase 9).
6. **Earbuds accept an ESP32 as an A2DP source.** Unverified.

## Power path (nothing connected yet)
**Confirmed:** none. No part in hand.

**Assumptions / plan (from CLAUDE.md rules, unverified):**
- TP4056 OUT is raw battery voltage (3.0–4.2 V). Use a **boost to 5 V → VIN** or a **buck-boost to 3.3 V**. Never connect the battery straight to the 3V3 pin.
- No load-sharing: **don't run the device while charging**.
- Default charge current ~1 A is too high for 1000 mAh. Change R_PROG for **~500 mA**.
- Regulator must handle Wi-Fi peaks (~500 mA).
- Multimeter-check polarity and voltage before attaching the ESP32 or camera. Supervise early charging.
- **No battery-life claims until current is measured** (idle, capture, upload, Bluetooth).

## Hardware bring-up order (Phase 7+)
1. Board alone on USB: `esptool.py chip_id`, flash the firmware, read the `[chip]` boot line.
2. Camera wired per `docs/wiring.md`: boot line `[camera] OK: OV7670 detected (PID 0x76 …)`.
3. Backend running with `--host 0.0.0.0`, `config.h` filled in, press BOOT: `[upload] OK … ocr=…`.
4. Re-run OCR evaluation on **real** captures (replaces SIMULATED results).
5. Only then: Bluetooth tone → backend audio → battery.
