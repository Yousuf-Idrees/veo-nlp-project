# VEO standalone camera + Bluetooth test

This folder is separate from the rest of the project, and nothing outside it is used.
- `src/main.cpp`: the whole ESP32 program (pins, camera setup, capture, Bluetooth).
- `receive_picture.py`: the laptop side. It saves each picture as a PNG.

Status: it compiles and the Python side was tested with a simulated ESP32.
The camera control (bit-banged SCCB), the 8 MHz clock and the start-up order come from the team's own sketch, which already talked to this camera successfully.
**It has not run on real hardware yet.**

## Wiring (OV7670 → ESP32)

| OV7670 | ESP32 | | OV7670 | ESP32 |
|---|---|---|---|---|
| 3.3V | 3V3 | | D0 | GPIO 4 |
| GND | GND | | D1 | GPIO 13 |
| SIOD | GPIO 21 (+10k to 3.3V) | | D2 | GPIO 23 |
| SIOC | GPIO 22 (+10k to 3.3V) | | D3 | GPIO 18 |
| XCLK | GPIO 27 | | D4 | GPIO 19 |
| PCLK | GPIO 35 | | D5 | GPIO 36 (VP) |
| VSYNC | GPIO 32 | | D6 | GPIO 39 (VN) |
| HREF | GPIO 33 | | D7 | GPIO 34 |
| RESET | GPIO 25 | | PWDN | GND |

## Run
```bash
cd test
pio run -t upload          # flash
pio device monitor         # watch the ESP32 log (115200)
```
1. Pair the laptop with **"VEO-Test"** in Bluetooth settings.
2. Install pyserial once: `pip install pyserial`
3. Find the Bluetooth port: `python receive_picture.py --list`
4. Connect: `python receive_picture.py --port COM7` (Windows: the "Outgoing" port) or `--port /dev/cu.VEO-Test` (macOS).
5. Type a command and press Enter. Pictures are saved in `pictures/`.

## Test in this order
1. **`p`: test pattern.** The ESP32 draws a pattern itself and sends it, with no camera involved. A checkerboard picture means Bluetooth works.
2. **`b`: color bars.** The camera sends its built-in stripes. Vertical gray stripes mean the 8 data wires work.
3. **`c`: real picture.**

## If something fails (read the ESP32 log)
| Log message | Fix |
|---|---|
| `OV7670 not answering` | Check the 3.3V/GND, SIOD/SIOC and XCLK wires. Add the 10k pull-ups |
| `no VSYNC pulse` | Check the VSYNC wire (GPIO 32) and XCLK |
| `line too short` | Raise `CLOCK_PRESCALER` at the top of `main.cpp` (8 → 12 → 16) |
| `frame ended after N lines` | Check the HREF (33) and PCLK (35) wires; try a bigger `CLOCK_PRESCALER` |
| The picture looks like noise or flat gray | Change `Y_OFFSET` to 0 or 2 (the log may print a HINT) |
| Pattern OK, every camera pixel the same | One or more data wires (D0–D7) are loose |
