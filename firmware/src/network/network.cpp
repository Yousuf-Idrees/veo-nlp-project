#include "network.h"

#include "../config/settings.h"
#if !IMAGE_LINK_BLUETOOTH  // Wi-Fi upload is compiled only when it is the picture link

#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>

#include "../camera/camera.h"
#include "../config/settings.h"

bool wifiConnect() {
  if (WiFi.status() == WL_CONNECTED) return true;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.printf("[wifi] connecting to \"%s\"", WIFI_SSID);
  const uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < WIFI_CONNECT_TIMEOUT_MS) {
    delay(250);
    Serial.print('.');
  }
  Serial.println();
  if (WiFi.status() != WL_CONNECTED) {
    Serial.printf("[wifi] FAILED after %d ms (status %d)\n", WIFI_CONNECT_TIMEOUT_MS, (int)WiFi.status());
    return false;
  }
  Serial.printf("[wifi] OK: ip %s, rssi %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
  return true;
}

// Copy the string value of "key":"..." that appears after `after` into out. No JSON library needed
// for two fields; the full response is not logged (it contains the OCR text).
static void extractField(const String &body, const char *after, const char *key, char *out, size_t outLen) {
  out[0] = '\0';
  int from = after ? body.indexOf(after) : 0;
  if (from < 0) return;
  String needle = String("\"") + key + "\":\"";
  int i = body.indexOf(needle, from);
  if (i < 0) return;
  i += needle.length();
  int j = body.indexOf('"', i);
  if (j < 0 || (size_t)(j - i) >= outLen) return;
  memcpy(out, body.c_str() + i, j - i);
  out[j - i] = '\0';
}

UploadResult uploadFrame(const camera_fb_t *fb, const char *lang) {
  UploadResult r = {};
  r.httpCode = -1;
  const FrameSpec &spec = activeFrameSpec();

  char url[160];
  snprintf(url, sizeof(url), "http://%s:%d/api/v1/frames?width=%u&height=%u&format=%s&lang=%s",
           BACKEND_HOST, BACKEND_PORT, (unsigned)fb->width, (unsigned)fb->height, spec.apiFormat, lang);

  for (int attempt = 1; attempt <= HTTP_MAX_ATTEMPTS; attempt++) {
    r.attempts = attempt;
    if (!wifiConnect()) {
      r.httpCode = -100;  // no Wi-Fi
    } else {
      HTTPClient http;
      http.setTimeout(HTTP_TIMEOUT_MS);
      http.setConnectTimeout(5000);
      if (!http.begin(url)) {
        r.httpCode = -101;  // bad URL
        return r;
      }
      http.addHeader("Content-Type", "application/octet-stream");
      const uint32_t t0 = millis();
      r.httpCode = http.POST(fb->buf, fb->len);
      const uint32_t ms = millis() - t0;

      if (r.httpCode == 200) {
        String body = http.getString();
        extractField(body, nullptr, "frame_id", r.frameId, sizeof(r.frameId));
        extractField(body, "\"ocr\"", "status", r.ocrStatus, sizeof(r.ocrStatus));
        r.ok = true;
        Serial.printf("[upload] OK in %u ms: frame %s, ocr=%s\n", (unsigned)ms, r.frameId, r.ocrStatus);
        http.end();
        return r;
      }
      // Show the backend's error code/message (never contains OCR text).
      String err = r.httpCode > 0 ? http.getString() : http.errorToString(r.httpCode);
      Serial.printf("[upload] attempt %d/%d failed: HTTP %d in %u ms: %.200s\n", attempt,
                    HTTP_MAX_ATTEMPTS, r.httpCode, (unsigned)ms, err.c_str());
      http.end();
      // 4xx = our request is wrong; retrying the same bytes won't help.
      if (r.httpCode >= 400 && r.httpCode < 500) return r;
    }
    if (attempt < HTTP_MAX_ATTEMPTS) delay(HTTP_RETRY_BASE_MS << (attempt - 1));
  }
  return r;
}

#endif  // !IMAGE_LINK_BLUETOOTH
