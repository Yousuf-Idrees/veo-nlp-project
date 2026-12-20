// Wi-Fi + HTTP upload of one raw frame to the backend (POST /api/v1/frames).
#pragma once
#include <esp_camera.h>

bool wifiConnect();  // bounded by WIFI_CONNECT_TIMEOUT_MS; true only if connected

struct UploadResult {
  bool ok;            // true only for HTTP 200 from the backend
  int httpCode;       // HTTP status, or negative HTTPClient error
  int attempts;
  char ocrStatus[16]; // "ok" | "no_text" | "low_quality" | "" if not parsed
  char frameId[40];
};

UploadResult uploadFrame(const camera_fb_t *fb, const char *lang);
