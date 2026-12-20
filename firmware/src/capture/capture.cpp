#include "capture.h"

#include <Arduino.h>

#include "../camera/camera.h"

const char *captureStatusName(CaptureStatus s) {
  switch (s) {
    case CaptureStatus::Ok: return "ok";
    case CaptureStatus::NoFrame: return "no_frame";
    case CaptureStatus::WrongFormat: return "wrong_format";
    case CaptureStatus::WrongSize: return "wrong_size";
  }
  return "unknown";
}

CaptureStatus captureFrame(camera_fb_t **out) {
  *out = nullptr;
  const FrameSpec &spec = activeFrameSpec();

  // With one buffer and GRAB_WHEN_EMPTY, the buffer may hold an old frame from
  // before the button press. Drop it so the user gets what they're looking at now.
  camera_fb_t *stale = esp_camera_fb_get();
  if (stale) esp_camera_fb_return(stale);

  camera_fb_t *fb = esp_camera_fb_get();
  if (!fb) return CaptureStatus::NoFrame;

  const size_t expected = (size_t)spec.width * spec.height * spec.bytesPerPixel;
  CaptureStatus st = CaptureStatus::Ok;
  if (fb->format != spec.format) {
    st = CaptureStatus::WrongFormat;
  } else if ((int)fb->width != spec.width || (int)fb->height != spec.height || fb->len != expected) {
    st = CaptureStatus::WrongSize;
  }
  Serial.printf("[capture] %s: %ux%u fmt=%d len=%u (expected %ux%u len=%u)\n", captureStatusName(st),
                (unsigned)fb->width, (unsigned)fb->height, (int)fb->format, (unsigned)fb->len,
                (unsigned)spec.width, (unsigned)spec.height, (unsigned)expected);
  if (st != CaptureStatus::Ok) {
    esp_camera_fb_return(fb);
    return st;
  }
  *out = fb;
  return st;
}

void captureRelease(camera_fb_t *fb) {
  if (fb) esp_camera_fb_return(fb);
}
