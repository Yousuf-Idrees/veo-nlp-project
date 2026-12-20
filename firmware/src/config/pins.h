// ESP32 <-> OV7670 (no FIFO) pin map. MUST match docs/wiring.md.
// PROPOSED, UNTESTED: verify the board and module before wiring.
#pragma once

#define CAM_PIN_PWDN -1   // tie OV7670 PWDN to GND
#define CAM_PIN_RESET 25  // driven by the camera driver (board has only one 3V3 pin)
#define CAM_PIN_XCLK 27
#define CAM_PIN_SIOD 21   // SCCB data
#define CAM_PIN_SIOC 22   // SCCB clock

#define CAM_PIN_D7 34
#define CAM_PIN_D6 39
#define CAM_PIN_D5 36
#define CAM_PIN_D4 19
#define CAM_PIN_D3 18
#define CAM_PIN_D2 23
#define CAM_PIN_D1 13
#define CAM_PIN_D0 4
#define CAM_PIN_VSYNC 32
#define CAM_PIN_HREF 33
#define CAM_PIN_PCLK 35

// On-board BOOT button (active low). Read only after boot.
#define PIN_CAPTURE_BUTTON 0
