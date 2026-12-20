// Bluetooth image link: sends ONE raw frame to the laptop over Classic Bluetooth
// serial (SPP), the wireless version of LiveOV7670's "send the image over UART".
// *** UNTESTED ON HARDWARE: compiles only. ***
//
// Packet (all integers little-endian):
//   "VEO1" | width u16 | height u16 | format u8 (1=gray8, 2=rgb565_be) | lang u8 (0=auto,1=en,2=ar)
//   | reserved u16 (0) | payload length u32 | payload | CRC-32 of payload u32 (same as zlib.crc32)
// Reply from the laptop (backend/scripts/bt_receiver.py): one text line "VEO:<status>\n",
// where status is ok | no_text | low_quality | error:<reason>.
#pragma once
#include <esp_camera.h>

bool btBegin();          // starts Bluetooth as BT_DEVICE_NAME; true if the stack started
bool btConnected();      // true while the laptop has the serial port open

struct BtSendResult {
  bool sent;             // whole packet written while connected
  bool replied;          // a "VEO:..." line arrived before BT_REPLY_TIMEOUT_MS
  char status[32];       // reply status, "" if none
};

BtSendResult btSendFrame(const camera_fb_t *fb, const char *apiFormat, const char *lang);

int btReadCommand();     // one command byte sent by the laptop (e.g. 'c'), or -1
