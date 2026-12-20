# Wiring: ESP32 ↔ OV7670 (no FIFO)

**Status: PROPOSED. Nothing has been wired or tested. Hardware not ordered/received.**
The firmware (`firmware/src/config/pins.h`) uses exactly this table. Change both together.

## Confirmed (from ESP32 datasheet / Espressif docs, not measured on our board)
- Strapping pins **0, 2, 5, 12, 15** set boot mode/flash voltage at reset. External circuits pulling them can stop the board booting.
- GPIO **6–11** connect to the module's SPI flash. Never use them.
- GPIO **34, 35, 36, 39** are **input-only** with **no internal pull-ups**. Fine for camera *outputs* (data, PCLK, VSYNC, HREF), unusable for XCLK/SCCB.
- The OV7670 sends image data on a **parallel** bus (D0–D7 + PCLK/VSYNC/HREF) and is configured over **SCCB** (I²C-like). Not SPI.
- The OV7670 needs an external clock on **XCLK**. Without a FIFO, the ESP32 must generate it (LEDC) and read every pixel in real time.

## Pin table (proposed)
| OV7670 pin | ESP32 GPIO | Direction (at ESP32) | Why this pin |
|---|---|---|---|
| 3V3 | 3V3 | power | Camera logic 3.3 V (see assumptions) |
| GND | GND | power | Common ground |
| SIOC (SCCB clock) | **22** | output | Default I²C SCL, not strapping |
| SIOD (SCCB data) | **21** | in/out | Default I²C SDA, not strapping |
| XCLK | **27** | output | Output-capable, not strapping, no boot-time activity |
| PCLK | **35** | input | Input-only pin, used for an input |
| VSYNC | **32** | input | Free general GPIO |
| HREF | **33** | input | Free general GPIO |
| D0 | **4** | input | Not strapping |
| D1 | **13** | input | Not strapping |
| D2 | **23** | input | Free |
| D3 | **18** | input | Free |
| D4 | **19** | input | Free |
| D5 | **36** (VP) | input | Input-only, used for an input |
| D6 | **39** (VN) | input | Input-only, used for an input |
| D7 | **34** | input | Input-only, used for an input |
| RESET | **25** | output | The board has only one 3V3 pin, so the driver drives RESET (high = running, and pulses it at start-up) |
| PWDN | GND | – | Saves a GPIO; camera always powered on |

**Capture button:** the DevKit's on-board **BOOT** button (GPIO0, active low). It's read only after boot, so it doesn't interfere with strapping. No extra wiring.

**Left free on purpose:** 26 (DAC pin, may help audio debugging later; also the fallback for PWDN if the board has only one free GND pin), 14 (outputs PWM during boot), 16, 17 (used by PSRAM on WROVER modules), 2, 5, 12, 15 (strapping), 1/3 (USB serial).

## Assumptions (must verify when parts arrive)
1. **Board is ESP32-WROOM-32 DevKit V1, 30-pin, no PSRAM.** Verify with `esptool.py chip_id` / `flash_id` and the module marking. If it is **WROVER** (has PSRAM), GPIO 16/17 are taken, which is fine since this table doesn't use them.
2. **OV7670 module is the 18-pin no-FIFO type** with pins labeled 3V3, GND, SIOC, SIOD, VSYNC, HREF, PCLK, XCLK, D7–D0, RESET, PWDN. Check the silkscreen. Some label D0–D7 as D2–D9 (OV7670 datasheet naming).
3. **Module runs from 3.3 V** and has its own regulators for the sensor's internal supplies. Measure before connecting.
4. **Module has pull-ups on SIOC/SIOD.** If SCCB fails, add 4.7 kΩ to 3.3 V.
5. **Espressif's `esp32-camera` driver supports OV7670** on this pin set (checked against the library source in Phase 6; see `docs/hardware.md`).
6. **Breadboard/jumper wires are short enough** for PCLK at the configured XCLK (12 MHz in firmware, `CAM_XCLK_HZ` in `settings.h`). Long wires can corrupt pixels. Try a lower XCLK if images are noisy.

## Before powering anything
- Multimeter: 3V3 and GND of the module are not shorted; ESP32 3V3 pin reads 3.3 V on USB.
- Check every wire against this table once, with the board unplugged.
- First power-up on USB only (no battery).

## Note: LiveOV7670 (Arduino) pins do NOT apply here
The LiveOV7670 project (indrekluuk) uses the same OV7670 camera (no FIFO), but it is written for an **Arduino Uno/Nano/Mega**:
- It reads the camera through AVR port registers on Arduino pins: D0–D3 on A0–A3, D4–D7 on PIN4–7, VSYNC on PIN2, XCLK on PIN3, PCLK on PIN12, SIOD/SIOC on A4/A5.
- It sends the image over the USB cable (UART).

Its code and pin numbers cannot run on an ESP32. VEO keeps the ESP32 table above, and the `esp32-camera` driver reads the camera.

Two LiveOV7670 practices still apply:
- **RESET:** it ties RESET to 3.3 V. VEO drives it from GPIO 25 instead, which has the same effect once the driver releases it.
- **SCCB pull-ups:** it puts 10 kΩ pull-up resistors from SIOD/SIOC to 3.3 V. **If the camera is not detected (`[camera] FAILED`), add these.**

The ESP32 sends the picture over **Bluetooth serial (SPP)**, the wireless version of LiveOV7670's UART link. See the README section "Firmware".
