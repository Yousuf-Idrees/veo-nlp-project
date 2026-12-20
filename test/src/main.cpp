// =====================================================================================
// VEO TEST: OV7670 camera -> ESP32 -> Bluetooth -> laptop.  ONE standalone file.
// *** NOT YET RUN ON HARDWARE (compiles only). ***
//
// Nothing else from the VEO project is used: no config files, no camera driver library.
// Ported from LiveOV7670 (github.com/indrekluuk/LiveOV7670, Arduino Uno). Taken from it:
//   - the OV7670 register settings (originally from the Linux ov7670 driver),
//   - 8 MHz camera clock + internal clock prescaler (slows the pixel clock),
//   - reading pixels by watching the pixel clock pin (PCLK) and reading 8 data pins,
//   - the padding it found: 1 extra byte at the start of each line, 5 extra lines (QVGA).
// From the team's own ESP32 sketch (proven on this board: the camera answered):
//   bit-banged SCCB, the LEDC 8 MHz XCLK setup, and the reset -> clock -> ID order.
// Changed for the ESP32: our pins, HREF is used to find each line (more robust than
// LiveOV7670's byte counting), the whole picture is stored in RAM and then sent over
// Bluetooth serial (SPP) instead of streamed over the USB cable.
//
// Picture: 320x240 grayscale (the Y = brightness bytes of YUV422), 76,800 bytes.
//
// Commands (type in the USB serial monitor, or send from receive_picture.py):
//   c = take a picture and send it        b = camera's built-in color-bar test picture
//   p = send a test pattern made by the ESP32 (tests Bluetooth only, no camera)
//   C / B / P = same, but the picture goes over the USB cable    r = restart the camera
//   i = info (camera ID, settings)        BOOT button = same as c
// =====================================================================================

#include <Arduino.h>
#include <BluetoothSerial.h>

#include "driver/ledc.h"

#include "soc/gpio_reg.h"

// ------------------------------- PINS (same as the VEO wiring, docs/wiring.md) --------
#define PIN_XCLK 27    // ESP32 -> camera clock (XCLK)
#define PIN_SIOD 21    // SCCB/I2C data  (10k pull-up to 3.3V recommended)
#define PIN_SIOC 22    // SCCB/I2C clock (10k pull-up to 3.3V recommended)
#define PIN_RESET 25   // camera RESET (low = reset). PWDN -> GND. 3.3V -> 3V3, GND -> GND
#define PIN_VSYNC 32
#define PIN_HREF 33
#define PIN_PCLK 35
#define PIN_D0 4
#define PIN_D1 13
#define PIN_D2 23
#define PIN_D3 18
#define PIN_D4 19
#define PIN_D5 36
#define PIN_D6 39
#define PIN_D7 34
#define PIN_BUTTON 0   // on-board BOOT button

// ------------------------------- SETTINGS (safe to change) ----------------------------
#define BT_NAME "VEO-Test"     // name to pair with on the laptop
#define IMG_W 320
#define IMG_H 240
#define XCLK_HZ 8000000        // LiveOV7670 uses 8 MHz
#define CLOCK_PRESCALER 16     // camera internal clock = XCLK/(N+1). Bigger = slower = safer.
                               // If the log says "line too short", raise it (12, 16, 24).
#define Y_OFFSET 0             // position of the first brightness byte in a line (0 measured on our board).
                               // If the picture looks like noise/flat gray, try 1.
#define SKIP_LINES 5           // LiveOV7670 QVGA_VERTICAL_PADDING
#define LINE_BYTES 644         // a complete line as measured on our board; fewer = bytes were missed
#define LINE_BUF_MAX (2 * IMG_W + 64)

// ------------------------------- OV7670 registers (from LiveOV7670) -------------------
#define OV7670_ADDR 0x21
struct Reg { uint8_t addr, val; };

static const Reg kRegsDefault[] = {  // LiveOV7670 regsDefault (Linux ov7670 driver)
  {0x12, 0x80}, {0x3a, 0x04}, {0x12, 0x00},
  {0x17, 0x13}, {0x18, 0x01}, {0x32, 0xb6}, {0x19, 0x02}, {0x1a, 0x7a}, {0x03, 0x0a},
  {0x0c, 0x00}, {0x3e, 0x00}, {0x70, 0x3a}, {0x71, 0x35}, {0x72, 0x11}, {0x73, 0xf0},
  {0xa2, 0x01}, {0x15, 0x00},
  {0x7a, 0x20}, {0x7b, 0x10}, {0x7c, 0x1e}, {0x7d, 0x35}, {0x7e, 0x5a}, {0x7f, 0x69},
  {0x80, 0x76}, {0x81, 0x80}, {0x82, 0x88}, {0x83, 0x8f}, {0x84, 0x96}, {0x85, 0xa3},
  {0x86, 0xaf}, {0x87, 0xc4}, {0x88, 0xd7}, {0x89, 0xe8},
  {0x13, 0xc0}, {0x00, 0x00}, {0x10, 0x00}, {0x0d, 0x40}, {0x14, 0x18},
  {0xa5, 0x05}, {0xab, 0x07}, {0x24, 0x95}, {0x25, 0x33}, {0x26, 0xe3}, {0x9f, 0x78},
  {0xa0, 0x68}, {0xa1, 0x03}, {0xa6, 0xd8}, {0xa7, 0xd8}, {0xa8, 0xf0}, {0xa9, 0x90},
  {0xaa, 0x94}, {0x13, 0xc5}, {0x30, 0x00}, {0x31, 0x00},
  {0x0e, 0x61}, {0x0f, 0x4b}, {0x16, 0x02}, {0x1e, 0x07}, {0x21, 0x02}, {0x22, 0x91},
  {0x29, 0x07}, {0x33, 0x0b}, {0x35, 0x0b}, {0x37, 0x1d}, {0x38, 0x71}, {0x39, 0x2a},
  {0x3c, 0x78}, {0x4d, 0x40}, {0x4e, 0x20}, {0x69, 0x00}, {0x74, 0x10},
  {0x8d, 0x4f}, {0x8e, 0x00}, {0x8f, 0x00}, {0x90, 0x00}, {0x91, 0x00}, {0x96, 0x00},
  {0x9a, 0x00}, {0xb0, 0x84}, {0xb1, 0x0c}, {0xb2, 0x0e}, {0xb3, 0x82}, {0xb8, 0x0a},
  {0x43, 0x0a}, {0x44, 0xf0}, {0x45, 0x34}, {0x46, 0x58}, {0x47, 0x28}, {0x48, 0x3a},
  {0x59, 0x88}, {0x5a, 0x88}, {0x5b, 0x44}, {0x5c, 0x67}, {0x5d, 0x49}, {0x5e, 0x0e},
  {0x6c, 0x0a}, {0x6d, 0x55}, {0x6e, 0x11}, {0x6f, 0x9e}, {0x6a, 0x40}, {0x01, 0x40},
  {0x02, 0x60}, {0x13, 0xc7},
  {0x4f, 0x80}, {0x50, 0x80}, {0x51, 0x00}, {0x52, 0x22}, {0x53, 0x5e}, {0x54, 0x80},
  {0x58, 0x9e}, {0x41, 0x08}, {0x3f, 0x00}, {0x75, 0x05}, {0x76, 0xe1}, {0x4c, 0x00},
  {0x77, 0x01}, {0x3d, 0x48}, {0x4b, 0x09}, {0xc9, 0x60}, {0x56, 0x40}, {0x34, 0x11},
  {0x3b, 0x12}, {0xa4, 0x82}, {0x96, 0x00}, {0x97, 0x30}, {0x98, 0x20}, {0x99, 0x30},
  {0x9a, 0x84}, {0x9b, 0x29}, {0x9c, 0x03}, {0x9d, 0x4c}, {0x9e, 0x3f}, {0x78, 0x04},
  {0x79, 0x01}, {0xc8, 0xf0}, {0x79, 0x0f}, {0xc8, 0x00}, {0x79, 0x10}, {0xc8, 0x7e},
  {0x79, 0x0a}, {0xc8, 0x80}, {0x79, 0x0b}, {0xc8, 0x01}, {0x79, 0x0c}, {0xc8, 0x0f},
  {0x79, 0x0d}, {0xc8, 0x20}, {0x79, 0x09}, {0xc8, 0x80}, {0x79, 0x02}, {0xc8, 0xc0},
  {0x79, 0x03}, {0xc8, 0x40}, {0x79, 0x05}, {0xc8, 0x30}, {0x79, 0x26},
};
static const Reg kRegsYUV422[] = {  // LiveOV7670 regsYUV422
  {0x12, 0x00}, {0x8c, 0x00}, {0x04, 0x00}, {0x40, 0xc0}, {0x14, 0x6a}, {0x4f, 0x80},
  {0x50, 0x80}, {0x51, 0x00}, {0x52, 0x22}, {0x53, 0x5e}, {0x54, 0x80}, {0x3d, 0x40},
};
// LiveOV7670 regsQVGA: vstart 0, vstop 240+5, hstart 174, hstop 34
static const Reg kRegsQVGA[] = {
  {0x19, 0 >> 1}, {0x1a, (240 + SKIP_LINES) >> 1},
  {0x03, ((0 & 1) << 1) | (((240 + SKIP_LINES) & 1) << 3)},
  {0x17, 174 >> 3}, {0x18, 34 >> 3}, {0x32, (174 & 7) | ((34 & 7) << 3)},
  {0x0c, 0x04}, {0x3e, 0x19}, {0x72, 0x11}, {0x73, 0xf1},
};

// ------------------------------- globals ---------------------------------------------
static BluetoothSerial g_bt;
static uint8_t *g_frame = nullptr;       // IMG_W * IMG_H grayscale
static uint8_t g_line[LINE_BUF_MAX];
static bool g_cameraOk = false;
static int g_lastLineBytes = 0;
static uint8_t g_firstRaw[48];   // raw bytes of the first image line (for 'i')

// GPIO 32-39 are read from GPIO_IN1_REG (bit 0 = GPIO32).
#define IN1_BIT(pin) (1u << ((pin) - 32))
static const uint32_t VSYNC_M = IN1_BIT(PIN_VSYNC), HREF_M = IN1_BIT(PIN_HREF), PCLK_M = IN1_BIT(PIN_PCLK);

// The 8 data pins are spread over two GPIO registers: rebuild one byte.
static inline __attribute__((always_inline)) uint8_t dataByte(uint32_t in0, uint32_t in1) {
  return ((in0 >> PIN_D0) & 1) | (((in0 >> PIN_D1) & 1) << 1) | (((in0 >> PIN_D2) & 1) << 2) |
         (((in0 >> PIN_D3) & 1) << 3) | (((in0 >> PIN_D4) & 1) << 4) |
         (((in1 >> (PIN_D5 - 32)) & 1) << 5) | (((in1 >> (PIN_D6 - 32)) & 1) << 6) |
         (((in1 >> (PIN_D7 - 32)) & 1) << 7);
}

static inline uint32_t cycles() { return ESP.getCycleCount(); }
static const uint32_t CYC_PER_MS = 240000;  // ESP32 default 240 MHz

// ------------------------------- SCCB (bit-banged, from the team's working sketch) --
static void sccbDelay() { delayMicroseconds(25); }

static void sccbStart() {
  pinMode(PIN_SIOD, OUTPUT_OPEN_DRAIN | PULLUP);
  pinMode(PIN_SIOC, OUTPUT_OPEN_DRAIN | PULLUP);
  digitalWrite(PIN_SIOD, HIGH);
  digitalWrite(PIN_SIOC, HIGH);
  sccbDelay();
  digitalWrite(PIN_SIOD, LOW);
  sccbDelay();
  digitalWrite(PIN_SIOC, LOW);
  sccbDelay();
}

static void sccbStop() {
  pinMode(PIN_SIOD, OUTPUT_OPEN_DRAIN | PULLUP);
  digitalWrite(PIN_SIOD, LOW);
  sccbDelay();
  digitalWrite(PIN_SIOC, HIGH);
  sccbDelay();
  digitalWrite(PIN_SIOD, HIGH);
  sccbDelay();
}

static bool sccbWriteByte(uint8_t data) {  // true = camera acknowledged
  pinMode(PIN_SIOD, OUTPUT_OPEN_DRAIN | PULLUP);
  for (int i = 7; i >= 0; i--) {
    digitalWrite(PIN_SIOD, ((data >> i) & 1) ? HIGH : LOW);
    sccbDelay();
    digitalWrite(PIN_SIOC, HIGH);
    sccbDelay();
    digitalWrite(PIN_SIOC, LOW);
    sccbDelay();
  }
  digitalWrite(PIN_SIOD, HIGH);
  pinMode(PIN_SIOD, INPUT_PULLUP);
  sccbDelay();
  digitalWrite(PIN_SIOC, HIGH);
  sccbDelay();
  bool ack = (digitalRead(PIN_SIOD) == LOW);
  digitalWrite(PIN_SIOC, LOW);
  sccbDelay();
  return ack;
}

static uint8_t sccbReadByte() {
  uint8_t val = 0;
  digitalWrite(PIN_SIOD, HIGH);
  pinMode(PIN_SIOD, INPUT_PULLUP);
  for (int i = 7; i >= 0; i--) {
    sccbDelay();
    digitalWrite(PIN_SIOC, HIGH);
    sccbDelay();
    if (digitalRead(PIN_SIOD)) val |= (1 << i);
    digitalWrite(PIN_SIOC, LOW);
    sccbDelay();
  }
  pinMode(PIN_SIOD, OUTPUT_OPEN_DRAIN | PULLUP);  // NACK: the camera sends only one byte
  digitalWrite(PIN_SIOD, HIGH);
  sccbDelay();
  digitalWrite(PIN_SIOC, HIGH);
  sccbDelay();
  digitalWrite(PIN_SIOC, LOW);
  sccbDelay();
  return val;
}

static bool writeRegOnce(uint8_t addr, uint8_t val) {
  sccbStart();
  bool ok = sccbWriteByte(OV7670_ADDR << 1);
  ok &= sccbWriteByte(addr);
  ok &= sccbWriteByte(val);
  sccbStop();
  delay(1);
  return ok;
}

static int readRegOnce(uint8_t addr) {  // SCCB: write the address, STOP, then read
  sccbStart();
  bool ok = sccbWriteByte(OV7670_ADDR << 1);
  ok &= sccbWriteByte(addr);
  sccbStop();
  delayMicroseconds(30);
  sccbStart();
  ok &= sccbWriteByte((OV7670_ADDR << 1) | 1);
  uint8_t val = sccbReadByte();
  sccbStop();
  delayMicroseconds(30);
  return ok ? val : -1;
}

static uint32_t g_sccbRetries = 0;  // how often the camera did not acknowledge (link quality)
static bool writeReg(uint8_t addr, uint8_t val) {
  for (int i = 0; i < 5; i++) {
    if (writeRegOnce(addr, val)) return true;
    g_sccbRetries++;
  }
  return false;
}
static int readReg(uint8_t addr) {
  for (int i = 0; i < 5; i++) {
    int v = readRegOnce(addr);
    if (v >= 0) return v;
    g_sccbRetries++;
  }
  return -1;
}

static void startXCLK() {  // 8 MHz on GPIO 27 (team's working LEDC setup)
  ledc_timer_config_t t = {};
  t.speed_mode = LEDC_LOW_SPEED_MODE;
  t.duty_resolution = LEDC_TIMER_1_BIT;
  t.timer_num = LEDC_TIMER_0;
  t.freq_hz = XCLK_HZ;
  t.clk_cfg = LEDC_AUTO_CLK;
  ledc_timer_config(&t);
  ledc_channel_config_t c = {};
  c.gpio_num = PIN_XCLK;
  c.speed_mode = LEDC_LOW_SPEED_MODE;
  c.channel = LEDC_CHANNEL_0;
  c.intr_type = LEDC_INTR_DISABLE;
  c.timer_sel = LEDC_TIMER_0;
  c.duty = 1;
  c.hpoint = 0;
  ledc_channel_config(&c);
}

static int writeTable(const Reg *t, size_t n) {
  int fails = 0;
  for (size_t i = 0; i < n; i++) {
    if (!writeReg(t[i].addr, t[i].val)) fails++;
    if (t[i].addr == 0x12 && (t[i].val & 0x80)) delay(500);  // after a reset (as LiveOV7670)
  }
  return fails;
}

// ------------------------------- camera setup ----------------------------------------
static bool cameraInit() {
  const int dataPins[] = {PIN_D0, PIN_D1, PIN_D2, PIN_D3, PIN_D4, PIN_D5, PIN_D6, PIN_D7,
                          PIN_VSYNC, PIN_HREF, PIN_PCLK};
  for (int p : dataPins) pinMode(p, INPUT);

  // 1) Reset pulse, 2) clock, then wait (same order as the team's working sketch).
  pinMode(PIN_RESET, OUTPUT);
  digitalWrite(PIN_RESET, LOW);
  delay(20);
  digitalWrite(PIN_RESET, HIGH);
  delay(50);
  startXCLK();
  delay(150);

  // 3) SCCB and identity check (OV7670: PID 0x76, VER 0x73).
  g_sccbRetries = 0;
  int idOk = 0;
  for (int i = 0; i < 20; i++) idOk += (readRegOnce(0x0a) == 0x76);
  Serial.printf("[camera] SCCB reliability: %d/20 ID reads correct\n", idOk);
  int pid = readReg(0x0a), ver = readReg(0x0b);
  Serial.printf("[camera] SCCB id: PID=0x%02x VER=0x%02x (expected 0x76 0x73)\n", pid & 0xff, ver & 0xff);
  if (pid != 0x76) {
    Serial.println("[camera] FAILED: OV7670 not answering. Check: 3.3V+GND, SIOD=21, SIOC=22,");
    Serial.println("         10k pull-ups SIOD/SIOC->3.3V, XCLK=27, RESET=25, PWDN->GND.");
    return false;
  }

  // 4) LiveOV7670 setup order: defaults -> YUV422 -> QVGA -> extras -> clock.
  int fails = writeTable(kRegsDefault, sizeof(kRegsDefault) / sizeof(Reg));
  fails += writeTable(kRegsYUV422, sizeof(kRegsYUV422) / sizeof(Reg));
  fails += writeTable(kRegsQVGA, sizeof(kRegsQVGA) / sizeof(Reg));
  int com10 = readReg(0x15), com6 = readReg(0x0f), dblv = readReg(0x6b);
  fails += !writeReg(0x15, (com10 & 0xff) | 0x20);  // no PCLK during horizontal blank
  fails += !writeReg(0x0f, (com6 & 0xff) | 0x80);   // no HREF during blank lines
  fails += !writeReg(0x11, 0x80 | CLOCK_PRESCALER); // internal clock = XCLK/(N+1)
  fails += !writeReg(0x6b, (dblv & 0x3f));          // PLL bypass
  Serial.printf("[camera] registers written, %d write error(s), %u retries\n", fails, (unsigned)g_sccbRetries);
  delay(300);  // let auto exposure settle a little
  return fails == 0;
}

// ------------------------------- capture ---------------------------------------------
// Waits until (IN1 & mask) == want, or timeout. Returns false on timeout.
static bool waitIn1(uint32_t mask, bool want, uint32_t ms) {
  const uint32_t t0 = cycles(), lim = ms * CYC_PER_MS;
  while (((REG_READ(GPIO_IN1_REG) & mask) != 0) != want) {
    if (cycles() - t0 > lim) return false;
  }
  return true;
}

// Reads one line while HREF is high. Interrupts are off only for one line (~1.5 ms).
static uint32_t g_vsyncGlitches = 0;
static int IRAM_ATTR __attribute__((optimize("O2"))) readLine() {
  int n = 0;
  noInterrupts();
  const uint32_t t0 = cycles(), lim = 20 * CYC_PER_MS;
  // wait for HREF high (line start), but stop if a new frame starts (VSYNC)
  uint32_t r1;
  do {
    r1 = REG_READ(GPIO_IN1_REG);
    // A real VSYNC lasts ms; ignore noise spikes by requiring 64 high samples in a row.
    if (r1 & VSYNC_M) {
      int k = 0;
      while (k < 64 && (REG_READ(GPIO_IN1_REG) & VSYNC_M)) k++;
      if (k == 64) { interrupts(); return -1; }
      g_vsyncGlitches++;
    }
    if (cycles() - t0 > lim) { interrupts(); return -2; }
  } while (!(r1 & HREF_M));
  while (true) {
    do {  // wait PCLK rising edge (data valid), or HREF low (line end)
      r1 = REG_READ(GPIO_IN1_REG);
    } while (!(r1 & PCLK_M) && (r1 & HREF_M) && cycles() - t0 < lim);
    if (!(r1 & HREF_M) || cycles() - t0 >= lim) break;
    const uint32_t in0 = REG_READ(GPIO_IN_REG);
    r1 = REG_READ(GPIO_IN1_REG);
    if (n < LINE_BUF_MAX) g_line[n] = dataByte(in0, r1);
    n++;
    // Wait PCLK low. PCLK can stop HIGH at the end of a line, so HREF must be watched too,
    // otherwise this runs on into the next line.
    do { r1 = REG_READ(GPIO_IN1_REG); } while ((r1 & PCLK_M) && (r1 & HREF_M) && cycles() - t0 < lim);
    if (!(r1 & HREF_M)) break;
  }
  interrupts();
  return n;
}

static uint8_t g_rowOk[IMG_H];  // rows read completely so far (kept across retries)
static bool captureFrame() {
  const uint32_t start = millis();
  // Fresh frame: wait for VSYNC pulse (high) then its end (low).
  if (!waitIn1(VSYNC_M, true, 4000)) {
    Serial.println("[capture] FAILED: no VSYNC pulse in 4 s. Check VSYNC=32 wire and XCLK=27.");
    return false;
  }
  if (!waitIn1(VSYNC_M, false, 1000)) {
    Serial.println("[capture] FAILED: VSYNC stuck high.");
    return false;
  }
  if (!waitIn1(HREF_M, true, 1000)) {
    Serial.println("[capture] FAILED: no HREF after VSYNC. Check HREF=33 wire.");
    return false;
  }
  waitIn1(HREF_M, false, 100);  // this first line is one of the SKIP_LINES
  g_vsyncGlitches = 0;
  int line = 1, y = 0, minBytes = 1 << 30, maxBytes = 0;
  uint64_t devEven = 0, devOdd = 0;  // to check Y_OFFSET: brightness bytes vary more than color bytes
  while (y < IMG_H) {
    int n = readLine();
    if (n < 0) {
      Serial.printf("[capture] stop reason: %s, VSYNC noise spikes ignored: %u\n",
                    n == -1 ? "real VSYNC" : "no HREF for 20 ms", (unsigned)g_vsyncGlitches);
      Serial.printf("[capture] FAILED: frame ended after %d lines (got %d of %d image lines).\n"
                    "          Check HREF=33 and PCLK=35 wires; try a bigger CLOCK_PRESCALER.\n",
                    line, y, IMG_H);
      return false;
    }
    line++;
    if (line <= SKIP_LINES) continue;  // padding lines at the top (LiveOV7670)
    if (n < minBytes) minBytes = n;
    if (n > maxBytes) maxBytes = n;
    // A damaged line (missed bytes) or one we already have: leave it, fill it from the next frame.
    if (n < LINE_BYTES || g_rowOk[y]) { y++; continue; }
    g_rowOk[y] = 1;
    if (y == 0) memcpy(g_firstRaw, g_line, sizeof(g_firstRaw));
    uint8_t *row = g_frame + y * IMG_W;
    for (int x = 0; x < IMG_W; x++) {
      row[x] = g_line[Y_OFFSET + 2 * x];
      devEven += abs((int)g_line[2 * x] - 128);
      devOdd += abs((int)g_line[2 * x + 1] - 128);
    }
    y++;
  }
  g_lastLineBytes = maxBytes;
  Serial.printf("[capture] OK in %lu ms: %dx%d, bytes per line %d..%d (expected about %d)\n",
                (unsigned long)(millis() - start), IMG_W, IMG_H, minBytes, maxBytes, 2 * IMG_W + 4);
  const bool yIsOdd = Y_OFFSET % 2 == 1;
  const uint64_t yDev = yIsOdd ? devOdd : devEven, cDev = yIsOdd ? devEven : devOdd;
  if (cDev > 2 * yDev)
    Serial.printf("[capture] HINT: the other byte position looks more like brightness.\n"
                  "          If the picture looks wrong, set Y_OFFSET to %d.\n", yIsOdd ? 0 : 1);
  return true;
}

static void makeTestPattern() {  // gradient + squares: shows if Bluetooth delivers bytes intact
  for (int y = 0; y < IMG_H; y++)
    for (int x = 0; x < IMG_W; x++)
      g_frame[y * IMG_W + x] = (((x / 40) + (y / 40)) % 2) ? (uint8_t)(x * 255 / (IMG_W - 1)) : 255 - (uint8_t)(y * 255 / (IMG_H - 1));
}

// ------------------------------- Bluetooth send --------------------------------------
// Packet (little-endian): "VEO1" | w u16 | h u16 | format u8 (1=gray8) | lang u8 | 0 u16 |
//                         length u32 | pixels | CRC-32 u32 (same as Python zlib.crc32)
static uint32_t crc32(const uint8_t *d, size_t n) {
  uint32_t c = 0xFFFFFFFFu;
  for (size_t i = 0; i < n; i++) {
    c ^= d[i];
    for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
  }
  return ~c;
}

static bool g_viaUsb = false;  // capital C/B/P commands send the picture over the USB cable

static bool btWriteAll(const uint8_t *p, size_t n) {
  if (g_viaUsb) return Serial.write(p, n) == n;
  size_t done = 0;
  uint32_t last = millis();
  while (done < n) {
    if (!g_bt.hasClient()) return false;
    size_t w = g_bt.write(p + done, n - done > 512 ? 512 : n - done);
    if (w) { done += w; last = millis(); }
    else if (millis() - last > 3000) return false;
    else delay(2);
  }
  return true;
}

static void sendFrame() {
  if (!g_viaUsb && !g_bt.hasClient()) {
    Serial.println("[bt] not sent: laptop not connected (run receive_picture.py)");
    return;
  }
  const uint32_t len = IMG_W * IMG_H;
  uint8_t hdr[16] = {'V', 'E', 'O', '1', IMG_W & 0xff, IMG_W >> 8, IMG_H & 0xff, IMG_H >> 8, 1, 0, 0, 0,
                     (uint8_t)len, (uint8_t)(len >> 8), (uint8_t)(len >> 16), (uint8_t)(len >> 24)};
  const uint32_t c = crc32(g_frame, len);
  const uint8_t tail[4] = {(uint8_t)c, (uint8_t)(c >> 8), (uint8_t)(c >> 16), (uint8_t)(c >> 24)};
  const uint32_t t0 = millis();
  bool ok = btWriteAll(hdr, 16) && btWriteAll(g_frame, len) && btWriteAll(tail, 4);
  const uint32_t ms = millis() - t0;
  if (!ok) {
    Serial.println("[bt] FAILED: link dropped during send");
    return;
  }
  Serial.printf("\n[send] sent %lu bytes in %lu ms (%.1f KB/s)\n", (unsigned long)len, (unsigned long)ms,
                ms ? len / (float)ms : 0.0f);
}

// Signal check: edges and pulse widths of VSYNC/HREF/PCLK, and activity of each data pin.
static void diagnose() {
  const uint32_t ms = 3000, lim = ms * CYC_PER_MS;
  uint32_t prev = REG_READ(GPIO_IN1_REG), hi[3] = {0}, rises[3] = {0}, shortHi[3] = {0}, t[3] = {0};
  const uint32_t m[3] = {VSYNC_M, HREF_M, PCLK_M};
  uint32_t minP[3], maxP[3] = {0}, hrefInFrame = 0, hrefMax = 0, n = 0;
  for (auto &v : minP) v = 0xffffffff;
  uint32_t or0 = 0, and0 = ~0u, or1 = 0, and1 = ~0u;
  const uint32_t t0 = cycles();
  while (cycles() - t0 < lim) {
    const uint32_t r = REG_READ(GPIO_IN1_REG), now = cycles(), ch = r ^ prev;
    const uint32_t r0 = REG_READ(GPIO_IN_REG);
    or0 |= r0; and0 &= r0; or1 |= r; and1 &= r; n++;
    for (int i = 0; i < 3; i++) {
      if (!(ch & m[i])) continue;
      if (r & m[i]) {
        rises[i]++; t[i] = now;
        if (i == 1) hrefInFrame++;
        if (i == 0) { if (hrefInFrame > hrefMax) hrefMax = hrefInFrame; hrefInFrame = 0; }
      } else if (t[i]) {
        const uint32_t w = (now - t[i]) / 240;
        if (w < minP[i]) minP[i] = w;
        if (w > maxP[i]) maxP[i] = w;
        if (w < 5) shortHi[i]++;
      }
    }
    prev = r;
  }
  const char *nm[3] = {"VSYNC", "HREF", "PCLK"};
  Serial.printf("[diag] %u samples in %u ms\n", (unsigned)n, (unsigned)ms);
  for (int i = 0; i < 3; i++)
    Serial.printf("[diag] %-5s rises=%u, high pulse %u..%u us, pulses <5us: %u\n", nm[i], (unsigned)rises[i],
                  (unsigned)minP[i], (unsigned)maxP[i], (unsigned)shortHi[i]);
  Serial.printf("[diag] most HREF lines between two VSYNCs: %u\n", (unsigned)hrefMax);
  const uint8_t o = dataByte(or0, or1), a = dataByte(and0, and1);
  for (int b = 0; b < 8; b++)
    Serial.printf("[diag] D%d: %s\n", b, !((o >> b) & 1) ? "STUCK LOW" : ((a >> b) & 1) ? "STUCK HIGH" : "toggles");
}

// Timeline of VSYNC/HREF events: where are the gaps inside a frame?
static void timeline() {
  static const int N = 1200;
  uint32_t *ev = (uint32_t *)malloc(N * 4);  // bit31 = VSYNC, bit30 = rise, rest = microseconds
  if (!ev) { Serial.println("[time] no memory"); return; }
  int k = 0;
  const uint32_t t0 = cycles();
  uint32_t prev = REG_READ(GPIO_IN1_REG);
  while (k < N && cycles() - t0 < 3500 * CYC_PER_MS) {
    const uint32_t r = REG_READ(GPIO_IN1_REG), ch = r ^ prev;
    if (ch & (VSYNC_M | HREF_M)) {
      const uint32_t us = (cycles() - t0) / 240;
      if (ch & VSYNC_M) ev[k++] = us | 0x80000000u | ((r & VSYNC_M) ? 0x40000000u : 0);
      else ev[k++] = us | ((r & HREF_M) ? 0x40000000u : 0);
    }
    prev = r;
  }
  uint32_t last = 0; int lines = 0;
  Serial.printf("[time] %d events\n", k);
  for (int i = 0; i < k; i++) {
    const uint32_t us = ev[i] & 0x3fffffff; const bool v = ev[i] >> 31, rise = (ev[i] >> 30) & 1;
    if (!v && rise) lines++;
    if (v || us - last > 5000) Serial.printf("[time] %7u us: %s %s, gap %u us, lines so far %d\n", (unsigned)us, v ? "VSYNC" : "HREF", rise ? "rise" : "fall", (unsigned)(us - last), lines);
    last = us;
  }
  free(ev);
  // Byte counts of 40 consecutive lines as readLine() sees them
  Serial.print("[time] bytes per line: ");
  static int cnt[40];
  for (int &c : cnt) c = readLine();
  for (int c : cnt) Serial.printf("%d ", c);
  Serial.println();
}

// Live view: one quick frame (fast clock, no retries), sent over USB even if a few rows are repaired.
static void liveFrame() {
  if (!g_cameraOk) { Serial.println("[live] FAILED: camera not ready"); return; }
  if (readReg(0x11) != (0x80 | 8)) { writeReg(0x11, 0x80 | 8); delay(100); }
  memset(g_rowOk, 0, sizeof(g_rowOk));
  captureFrame();
  int ok = 0;
  for (uint8_t r : g_rowOk) ok += r;
  if (ok < IMG_H / 4) return;  // skipped frame: the next request tries again
  for (int y = 1; y < IMG_H; y++)
    if (!g_rowOk[y]) memcpy(g_frame + y * IMG_W, g_frame + (y - 1) * IMG_W, IMG_W);
  g_viaUsb = true;
  sendFrame();
}

// ------------------------------- commands --------------------------------------------
static void printInfo() {
  Serial.printf("[info] camera=%s bt=\"%s\" laptop=%s free heap=%u, XCLK=%d Hz, prescaler=%d, Y_OFFSET=%d\n",
                g_cameraOk ? "ok" : "NOT OK", BT_NAME, g_bt.hasClient() ? "connected" : "not connected",
                (unsigned)ESP.getFreeHeap(), XCLK_HZ, CLOCK_PRESCALER, Y_OFFSET);
  if (g_cameraOk)
    Serial.printf("[info] PID=0x%02x VER=0x%02x CLKRC=0x%02x COM7=0x%02x last line=%d bytes\n", readReg(0x0a),
                  readReg(0x0b), readReg(0x11), readReg(0x12), g_lastLineBytes);
  if (g_lastLineBytes) {
    Serial.print("[info] first line raw bytes (Y,U,Y,V...): ");
    for (uint8_t b : g_firstRaw) Serial.printf("%02X ", b);
    Serial.println();
  }
}

static void handle(int cmd) {
  g_viaUsb = (cmd == 'C' || cmd == 'B' || cmd == 'P');
  if (g_viaUsb) cmd += 32;
  switch (cmd) {
    case 'c':
    case 'b': {
      if (!g_cameraOk) {
        Serial.println("[capture] camera not ready (see errors at start). 'p' still tests Bluetooth.");
        return;
      }
      writeReg(0x11, 0x80 | CLOCK_PRESCALER);  // the live view uses a faster clock
      if (cmd == 'b') writeReg(0x42, (readReg(0x42) & 0xff) | 0x08);  // color bars ON (LiveOV7670 showColorBars)
      Serial.println(cmd == 'b' ? "[capture] color-bar test picture..." : "[capture] taking picture...");
      // Up to 6 frames: each one fills the rows that were damaged or skipped before.
      memset(g_rowOk, 0, sizeof(g_rowOk));
      int missing = IMG_H;
      for (int i = 0; i < 6 && missing > 0; i++) {
        captureFrame();
        missing = 0;
        for (uint8_t r : g_rowOk) missing += !r;
        Serial.printf("[capture] frame %d: %d damaged row(s) left\n", i + 1, missing);
      }
      const bool ok = missing <= IMG_H / 20;  // refuse to send a picture with >5% damaged rows
      if (!ok) Serial.println("[capture] FAILED: too many damaged rows");
      for (int y = 0; ok && y < IMG_H; y++) {  // the few left: copy the nearest good row above/below
        if (g_rowOk[y]) continue;
        for (int d = 1; d < IMG_H; d++) {
          int s = (y >= d && g_rowOk[y - d]) ? y - d : (y + d < IMG_H && g_rowOk[y + d]) ? y + d : -1;
          if (s >= 0) { memcpy(g_frame + y * IMG_W, g_frame + s * IMG_W, IMG_W); break; }
        }
      }
      if (cmd == 'b') writeReg(0x42, readReg(0x42) & 0xf7);  // color bars OFF
      if (ok) sendFrame();
      break;
    }
    case 'p':
      makeTestPattern();
      Serial.println("[test] sending ESP32-made test pattern");
      sendFrame();
      break;
    case 'r':
      g_cameraOk = cameraInit();
      break;
    case 'L':
      liveFrame();
      break;
    case 't':
      timeline();
      break;
    case 'd':
      diagnose();
      break;
    case 'i':
      printInfo();
      break;
    default:
      break;
  }
}

void setup() {
  Serial.begin(921600);
  delay(300);
  Serial.println("\n=== VEO TEST: OV7670 -> ESP32 -> Bluetooth (standalone) ===");
  Serial.printf("[chip] %s, %d MHz, free heap %u\n", ESP.getChipModel(), (int)ESP.getCpuFreqMHz(), (unsigned)ESP.getFreeHeap());
  pinMode(PIN_BUTTON, INPUT_PULLUP);

  // Reserve the picture memory first, while RAM is still in one piece.
  g_frame = (uint8_t *)malloc(IMG_W * IMG_H);
  if (!g_frame) {
    Serial.println("[memory] FAILED: cannot reserve 76,800 bytes for the picture");
    while (true) delay(1000);
  }
  g_cameraOk = cameraInit();
  if (!g_bt.begin(BT_NAME)) Serial.println("[bt] FAILED to start Bluetooth");
  else Serial.printf("[bt] ready: pair the laptop with \"%s\"\n", BT_NAME);
  printInfo();
  Serial.println("Commands: c=picture  b=color bars  p=test pattern (no camera)  i=info  (or BOOT button)");
}

void loop() {
  static int last = HIGH;
  int now = digitalRead(PIN_BUTTON);
  if (now != last) {
    delay(30);
    if (digitalRead(PIN_BUTTON) == now) {
      last = now;
      if (now == LOW) handle('c');
    }
  }
  if (Serial.available()) handle(Serial.read());
  if (g_bt.available()) handle(g_bt.read());
  delay(5);
}
