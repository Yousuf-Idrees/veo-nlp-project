#include "bt_link.h"

#include "../config/settings.h"
#if IMAGE_LINK_BLUETOOTH  // Bluetooth code is compiled only when it is the picture link

#include <Arduino.h>
#include <BluetoothSerial.h>

#include "../config/settings.h"

static BluetoothSerial g_bt;
static bool g_started = false;

// Standard CRC-32 (poly 0xEDB88320), identical to Python's zlib.crc32. Bitwise: no 1 KB table.
static uint32_t crc32(const uint8_t *data, size_t len) {
  uint32_t crc = 0xFFFFFFFFu;
  for (size_t i = 0; i < len; i++) {
    crc ^= data[i];
    for (int k = 0; k < 8; k++) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
  }
  return ~crc;
}

static void putU16(uint8_t *p, uint16_t v) { p[0] = v & 0xFF; p[1] = v >> 8; }
static void putU32(uint8_t *p, uint32_t v) {
  for (int i = 0; i < 4; i++) p[i] = (v >> (8 * i)) & 0xFF;
}

bool btBegin() {
  if (g_started) return true;
  Serial.printf("[bt] starting \"%s\", free heap %u\n", BT_DEVICE_NAME, (unsigned)ESP.getFreeHeap());
  g_started = g_bt.begin(BT_DEVICE_NAME);
  if (!g_started) {
    Serial.println("[bt] FAILED to start Bluetooth (out of memory or BT disabled)");
    return false;
  }
  Serial.printf("[bt] OK: pair the laptop with \"%s\", then run bt_receiver.py. free heap %u\n",
                BT_DEVICE_NAME, (unsigned)ESP.getFreeHeap());
  return true;
}

bool btConnected() { return g_started && g_bt.hasClient(); }

// Writes all bytes in chunks; false if the link drops or a chunk stalls.
static bool writeAll(const uint8_t *p, size_t n) {
  size_t done = 0;
  uint32_t lastProgress = millis();
  while (done < n) {
    if (!g_bt.hasClient()) return false;
    size_t chunk = n - done < BT_CHUNK_BYTES ? n - done : BT_CHUNK_BYTES;
    size_t w = g_bt.write(p + done, chunk);
    if (w > 0) {
      done += w;
      lastProgress = millis();
    } else if (millis() - lastProgress > BT_WRITE_STALL_MS) {
      return false;
    } else {
      delay(2);
    }
  }
  return true;
}

BtSendResult btSendFrame(const camera_fb_t *fb, const char *apiFormat, const char *lang) {
  BtSendResult r = {};
  if (!btConnected()) {
    Serial.println("[bt] not sent: no laptop connected (is bt_receiver.py running?)");
    return r;
  }
  while (g_bt.available()) g_bt.read();  // drop stale bytes so we read only this frame's reply

  uint8_t hdr[16];
  memcpy(hdr, "VEO1", 4);
  putU16(hdr + 4, (uint16_t)fb->width);
  putU16(hdr + 6, (uint16_t)fb->height);
  hdr[8] = strcmp(apiFormat, "gray8") == 0 ? 1 : 2;
  hdr[9] = strcmp(lang, "en") == 0 ? 1 : strcmp(lang, "ar") == 0 ? 2 : 0;
  putU16(hdr + 10, 0);
  putU32(hdr + 12, (uint32_t)fb->len);
  uint8_t crc[4];
  putU32(crc, crc32(fb->buf, fb->len));

  const uint32_t t0 = millis();
  r.sent = writeAll(hdr, sizeof(hdr)) && writeAll(fb->buf, fb->len) && writeAll(crc, sizeof(crc));
  g_bt.flush();
  const uint32_t ms = millis() - t0;
  if (!r.sent) {
    Serial.printf("[bt] FAILED: link dropped or stalled after %u ms\n", (unsigned)ms);
    return r;
  }
  Serial.printf("[bt] sent %u B in %u ms (%.1f KB/s), waiting for laptop reply\n", (unsigned)fb->len,
                (unsigned)ms, ms ? fb->len / (float)ms : 0.0f);

  // Wait (bounded) for one "VEO:<status>" line.
  char line[48];
  size_t n = 0;
  const uint32_t start = millis();
  while (millis() - start < BT_REPLY_TIMEOUT_MS) {
    if (!g_bt.available()) {
      delay(5);
      continue;
    }
    char c = (char)g_bt.read();
    if (c == '\n') {
      line[n] = '\0';
      if (strncmp(line, "VEO:", 4) == 0) {
        strlcpy(r.status, line + 4, sizeof(r.status));
        r.replied = true;
        return r;
      }
      n = 0;  // ignore any other line
    } else if (c != '\r' && n < sizeof(line) - 1) {
      line[n++] = c;
    }
  }
  Serial.printf("[bt] no reply within %d ms\n", BT_REPLY_TIMEOUT_MS);
  return r;
}

int btReadCommand() { return (g_started && g_bt.available()) ? g_bt.read() : -1; }

#endif  // IMAGE_LINK_BLUETOOTH
