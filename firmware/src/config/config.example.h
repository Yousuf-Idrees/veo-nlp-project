// Copy to config.h (same folder) and fill in. config.h is gitignored.
// Only Wi-Fi + the laptop address live here. NO API keys: AI runs on the backend.
#pragma once

#define WIFI_SSID "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// Laptop running: uvicorn app.main:app --host 0.0.0.0 --port 8000  (trusted LAN only)
#define BACKEND_HOST "192.168.1.50"
#define BACKEND_PORT 8000

// Language of the text: "auto" (VEO's language ID picks; recommended), "en" or "ar".
#define OCR_LANG "auto"

// 1 = 320x240 grayscale (best OCR in simulation, 76,800 B)
// 0 = 160x120 RGB565    (38,400 B; fallback if RAM is too tight)
#define FRAME_MODE_QVGA_GRAY 1

// Picture link: 1 = Bluetooth to the laptop (run backend/scripts/bt_receiver.py), 0 = Wi-Fi.
// With Bluetooth, the Wi-Fi settings above are not used.
#define IMAGE_LINK_BLUETOOTH 1
#define BT_DEVICE_NAME "VEO-Glasses"
