#include "camera.h"

#include <Arduino.h>

#include "../config/pins.h"
#include "../config/settings.h"

// RGB565 byte order from esp32-camera on OV7670 is ASSUMED high-byte-first ("rgb565_be").
// Verify on hardware: if colors look wrong in the backend, switch to "rgb565_le".
static const FrameSpec kQvgaGray = {320, 240, PIXFORMAT_GRAYSCALE, "gray8", 1};
static const FrameSpec kQqvgaRgb = {160, 120, PIXFORMAT_RGB565, "rgb565_be", 2};

const FrameSpec &activeFrameSpec() {
  return FRAME_MODE_QVGA_GRAY ? kQvgaGray : kQqvgaRgb;
}

esp_err_t cameraInit() {
  const FrameSpec &spec = activeFrameSpec();

  camera_config_t cfg = {};
  cfg.pin_pwdn = CAM_PIN_PWDN;
  cfg.pin_reset = CAM_PIN_RESET;
  cfg.pin_xclk = CAM_PIN_XCLK;
  cfg.pin_sccb_sda = CAM_PIN_SIOD;
  cfg.pin_sccb_scl = CAM_PIN_SIOC;
  cfg.pin_d7 = CAM_PIN_D7;
  cfg.pin_d6 = CAM_PIN_D6;
  cfg.pin_d5 = CAM_PIN_D5;
  cfg.pin_d4 = CAM_PIN_D4;
  cfg.pin_d3 = CAM_PIN_D3;
  cfg.pin_d2 = CAM_PIN_D2;
  cfg.pin_d1 = CAM_PIN_D1;
  cfg.pin_d0 = CAM_PIN_D0;
  cfg.pin_vsync = CAM_PIN_VSYNC;
  cfg.pin_href = CAM_PIN_HREF;
  cfg.pin_pclk = CAM_PIN_PCLK;
  cfg.xclk_freq_hz = CAM_XCLK_HZ;
  cfg.ledc_timer = LEDC_TIMER_0;
  cfg.ledc_channel = LEDC_CHANNEL_0;
  cfg.pixel_format = spec.format;
  cfg.frame_size = (spec.width == 320) ? FRAMESIZE_QVGA : FRAMESIZE_QQVGA;
  cfg.jpeg_quality = 0;                  // unused: OV7670 has no JPEG
  cfg.fb_count = 1;                      // one buffer: no PSRAM, RAM is tight
  cfg.fb_location = CAMERA_FB_IN_DRAM;   // no PSRAM on the assumed board
  cfg.grab_mode = CAMERA_GRAB_WHEN_EMPTY;

  Serial.printf("[camera] init %dx%d %s, xclk %d Hz, free heap %u, largest block %u\n",
                spec.width, spec.height, spec.apiFormat, CAM_XCLK_HZ,
                (unsigned)ESP.getFreeHeap(), (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_8BIT));

  esp_err_t err = esp_camera_init(&cfg);
  if (err != ESP_OK) {
    Serial.printf("[camera] FAILED: esp_camera_init error 0x%x (%s)\n", err, esp_err_to_name(err));
    return err;
  }

  sensor_t *s = esp_camera_sensor_get();
  if (s == nullptr) {
    Serial.println("[camera] FAILED: no sensor handle");
    esp_camera_deinit();
    return ESP_ERR_CAMERA_NOT_DETECTED;
  }
  if (s->id.PID != OV7670_PID) {
    Serial.printf("[camera] FAILED: detected sensor PID 0x%02x, expected OV7670 0x%02x\n", s->id.PID, OV7670_PID);
    esp_camera_deinit();
    return ESP_ERR_CAMERA_NOT_SUPPORTED;
  }
  Serial.printf("[camera] OK: OV7670 detected (PID 0x%02x VER 0x%02x), free heap %u\n",
                s->id.PID, s->id.VER, (unsigned)ESP.getFreeHeap());
  return ESP_OK;
}
