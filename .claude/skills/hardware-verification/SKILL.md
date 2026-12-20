---
name: hardware-verification
description: Use for VEO power design, battery/TP4056 checks, wiring docs, feasibility reports, and anything that must separate confirmed facts from assumptions.
---

# Hardware Verification

## Output format (every hardware doc)
Two sections: **Confirmed** (measured or read from datasheet/schematic, with source) and **Assumptions** (to verify). Never mix them.

## Power path checklist
1. Identify exact TP4056 module; read its schematic. Protection IC (DW01 + FS8205) present? Charge current resistor (default ~1 A, too high for 1000 mAh; target ~500 mA or less).
2. Battery: 3.0-4.2 V range, check max discharge rating.
3. TP4056 is a charger only. Check load-sharing support. Do not assume it powers the ESP32 while charging.
4. Add regulator (3.3 V or 5 V per board input) rated for Wi-Fi peaks (~500 mA). Use a boost/buck-boost, not an LDO, if battery < 3.5 V must still work.
5. Confirm ESP32 board input (VIN 5 V vs 3V3 pin) and camera supply (3.3 V, 2.8 V analog on some modules).
6. Multimeter-test polarity and voltage before attaching ESP32 or camera.
7. Charging tested separately and supervised.

## Rules
- Never connect the battery directly to an input outside its voltage range.
- No runtime claims until current is measured (idle, capture, upload).
- Keep wiring away from skin/eyes; protect exposed contacts.

## Deliverables
`docs/hardware.md` (exact parts, voltages, protection, charging) and `docs/wiring.md` (GPIO table).
