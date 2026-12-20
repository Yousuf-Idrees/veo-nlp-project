// Loads config.h if present, otherwise the example (so a fresh clone still compiles).
#pragma once

#if __has_include("config.h")
#include "config.h"
#else
#warning "firmware/src/config/config.h missing: using config.example.h placeholders (will not connect)"
#include "config.example.h"
#endif

// Camera clock. The driver's register tables assume 12 MHz (comment in ov7670.c).
// Lower it if images are noisy over long jumper wires.
#define CAM_XCLK_HZ 12000000

// Network limits (bounded: no endless retries).
#define WIFI_CONNECT_TIMEOUT_MS 15000
#define HTTP_TIMEOUT_MS 20000   // backend OCR takes ~0.5-1.5 s; generous for Wi-Fi
#define HTTP_MAX_ATTEMPTS 3
#define HTTP_RETRY_BASE_MS 500  // 500, 1000 ms between attempts

// How the picture leaves the ESP32 (can be overridden in config.h):
//   1 = Classic Bluetooth serial (SPP) to the laptop's bt_receiver.py (Wi-Fi stays OFF)
//   0 = Wi-Fi HTTP upload straight to the backend
#ifndef IMAGE_LINK_BLUETOOTH
#define IMAGE_LINK_BLUETOOTH 1
#endif
#ifndef BT_DEVICE_NAME
#define BT_DEVICE_NAME "VEO-Glasses"
#endif
#define BT_CHUNK_BYTES 512        // bytes per write call
#define BT_WRITE_STALL_MS 3000    // give up if no byte goes out for this long
#define BT_REPLY_TIMEOUT_MS 20000 // laptop OCR takes ~0.5-1.5 s; generous
