// On-demand single-frame capture with validation. No streaming, no background capture.
#pragma once
#include <esp_camera.h>

enum class CaptureStatus { Ok, NoFrame, WrongFormat, WrongSize };

const char *captureStatusName(CaptureStatus s);

// Grabs ONE fresh frame and validates it against the active FrameSpec.
// On Ok, *out holds the frame: the caller MUST call captureRelease(*out).
CaptureStatus captureFrame(camera_fb_t **out);

void captureRelease(camera_fb_t *fb);
