// OV7670 setup via Espressif esp32-camera (OV7670 support confirmed in the framework build).
#pragma once
#include <esp_camera.h>

struct FrameSpec {
  int width;
  int height;
  pixformat_t format;     // PIXFORMAT_GRAYSCALE or PIXFORMAT_RGB565
  const char *apiFormat;  // backend format name: "gray8" or "rgb565_be"
  int bytesPerPixel;
};

// The frame mode chosen in config (FRAME_MODE_QVGA_GRAY).
const FrameSpec &activeFrameSpec();

// Initializes the camera. Returns ESP_OK only if the sensor was detected AND is an OV7670.
esp_err_t cameraInit();
