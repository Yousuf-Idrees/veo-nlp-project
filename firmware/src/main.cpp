// VEO firmware. *** UNTESTED ON HARDWARE: compiles only. ***
// Flow: press BOOT (or send 'c' over USB serial or Bluetooth) -> capture ONE frame -> validate ->
// send raw pixels to the laptop -> print OCR status. Nothing is captured otherwise.
// Link (config IMAGE_LINK_BLUETOOTH): 1 = Bluetooth serial to backend/scripts/bt_receiver.py,
// 0 = Wi-Fi HTTP upload. Camera pins are the same in both modes (config/pins.h).
// Not here yet: earbud audio (Bluetooth A2DP, Phase 9), battery monitoring (Phase 10).

#include <Arduino.h>

#include "bluetooth/bt_link.h"
#include "camera/camera.h"
#include "capture/capture.h"
#include "config/pins.h"
#include "config/settings.h"
#if !IMAGE_LINK_BLUETOOTH
#include <WiFi.h>

#include "network/network.h"
#endif

static bool g_cameraReady = false;
static char g_lang[5] = OCR_LANG;  // "auto" | "en" | "ar"

static void printStatus() {
#if IMAGE_LINK_BLUETOOTH
  Serial.printf("[status] camera=%s link=bluetooth \"%s\" laptop=%s lang=%s frame=%dx%d %s heap=%u\n",
                g_cameraReady ? "ready" : "NOT READY", BT_DEVICE_NAME,
                btConnected() ? "connected" : "not connected", g_lang, activeFrameSpec().width,
                activeFrameSpec().height, activeFrameSpec().apiFormat, (unsigned)ESP.getFreeHeap());
#else
  Serial.printf("[status] camera=%s wifi=%s lang=%s frame=%dx%d %s backend=%s:%d heap=%u\n",
                g_cameraReady ? "ready" : "NOT READY",
                WiFi.status() == WL_CONNECTED ? "connected" : "disconnected", g_lang,
                activeFrameSpec().width, activeFrameSpec().height, activeFrameSpec().apiFormat,
                BACKEND_HOST, BACKEND_PORT, (unsigned)ESP.getFreeHeap());
#endif
}

static void captureAndSend() {
  if (!g_cameraReady) {
    Serial.println("[capture] refused: camera not ready (see init error above)");
    return;
  }
  camera_fb_t *fb = nullptr;
  CaptureStatus st = captureFrame(&fb);
  if (st != CaptureStatus::Ok) {
    Serial.printf("[capture] FAILED: %s\n", captureStatusName(st));
    return;
  }
#if IMAGE_LINK_BLUETOOTH
  BtSendResult b = btSendFrame(fb, activeFrameSpec().apiFormat, g_lang);
  captureRelease(fb);  // free the frame buffer as soon as it's sent
  if (!b.sent) {
    Serial.println("[result] NOT sent over Bluetooth");
  } else if (!b.replied) {
    Serial.println("[result] sent, but the laptop did not answer (check bt_receiver.py / backend)");
  } else if (strcmp(b.status, "ok") == 0) {
    Serial.println("[result] text read. Ask about it in the companion app.");
  } else {
    Serial.printf("[result] laptop says %s: move closer / hold still and press again\n", b.status);
  }
#else
  UploadResult r = uploadFrame(fb, g_lang);
  captureRelease(fb);  // free the frame buffer as soon as it's sent
  if (!r.ok) {
    Serial.printf("[result] NOT sent (HTTP %d after %d attempt(s))\n", r.httpCode, r.attempts);
  } else if (strcmp(r.ocrStatus, "ok") == 0) {
    Serial.println("[result] text read. Ask about it in the companion app.");
  } else {
    Serial.printf("[result] backend says %s: move closer / hold still and press again\n",
                  r.ocrStatus[0] ? r.ocrStatus : "(unknown)");
  }
#endif
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\n=== VEO firmware (UNTESTED ON HARDWARE) ===");
  Serial.printf("[chip] %s rev %d, %d core(s), flash %u B, psram %u B\n", ESP.getChipModel(),
                ESP.getChipRevision(), ESP.getChipCores(), (unsigned)ESP.getFlashChipSize(),
                (unsigned)ESP.getPsramSize());

  pinMode(PIN_CAPTURE_BUTTON, INPUT_PULLUP);
  // Camera first: its frame buffer needs one big contiguous block before the radio takes RAM.
  g_cameraReady = (cameraInit() == ESP_OK);
#if IMAGE_LINK_BLUETOOTH
  // Wi-Fi code is not even compiled in this mode: smaller program, Wi-Fi never starts.
  btBegin();
#else
  wifiConnect();
#endif
  printStatus();
  Serial.println("Press BOOT or send: c=capture, l=cycle auto/en/ar, i=status");
}

void loop() {
  // Button: act on a debounced press (HIGH -> LOW), once per press.
  static int last = HIGH;
  static uint32_t lastChange = 0;
  int now = digitalRead(PIN_CAPTURE_BUTTON);
  if (now != last && millis() - lastChange > 50) {
    lastChange = millis();
    last = now;
    if (now == LOW) captureAndSend();
  }

#if IMAGE_LINK_BLUETOOTH
  if (btReadCommand() == 'c') captureAndSend();  // laptop can trigger a capture too
#endif

  if (Serial.available()) {
    switch (Serial.read()) {
      case 'c': captureAndSend(); break;
      case 'l':  // cycle auto -> en -> ar
        strcpy(g_lang, strcmp(g_lang, "auto") == 0 ? "en" : strcmp(g_lang, "en") == 0 ? "ar" : "auto");
        Serial.printf("[lang] %s\n", g_lang);
        break;
      case 'i': printStatus(); break;
      default: break;
    }
  }
  delay(10);
}
