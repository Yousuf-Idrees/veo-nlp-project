"""VEO TEST receiver: get pictures from the ESP32 over Bluetooth and save them as PNG.

Standalone: needs only Python 3.10+ and pyserial  (pip install pyserial).
Works with test/src/main.cpp (Bluetooth name "VEO-Test").

  1. Flash the ESP32:   cd test && pio run -t upload
  2. Pair the laptop with "VEO-Test" in Bluetooth settings.
  3. python receive_picture.py --list                  -> find the port
     python receive_picture.py --port COM7             (Windows: the "Outgoing" COM port)
     python receive_picture.py --port /dev/cu.VEO-Test (macOS)
  4. Type a command + Enter:
       c (or just Enter) = take a picture      b = camera color-bar test picture
       p = ESP32-made test pattern (tests Bluetooth only)      q = quit
     Pictures are saved in ./pictures/ and the path is printed.

Packet from the ESP32 (little-endian): "VEO1" | width u16 | height u16 | format u8 (1=gray8)
| lang u8 | reserved u16 | length u32 | pixels | CRC-32 u32 (zlib.crc32 of the pixels).
"""

import argparse
import struct
import sys
import threading
import time
import zlib
from pathlib import Path

MAGIC = b"VEO1"
HEADER = struct.Struct("<4sHHBBHI")


class BadPacket(Exception):
    pass


def read_exact(read, n, deadline):
    buf = bytearray()
    while len(buf) < n:
        if time.monotonic() > deadline:
            raise BadPacket(f"timeout: got {len(buf):,} of {n:,} bytes")
        chunk = read(n - len(buf))
        if chunk:
            buf.extend(chunk)
    return bytes(buf)


def read_packet(read, timeout_s=30.0):
    """Return (width, height, pixels, seconds), or None if nothing arrived."""
    window = b""
    while window != MAGIC:  # skip anything until the start marker
        b = read(1)
        if not b:
            return None
        window = (window + b)[-4:]
    t0 = time.monotonic()
    deadline = t0 + timeout_s
    _, w, h, fmt, _, _, length = HEADER.unpack(MAGIC + read_exact(read, HEADER.size - 4, deadline))
    if fmt != 1:
        raise BadPacket(f"unexpected format {fmt} (this test only sends grayscale)")
    if not (0 < w <= 640 and 0 < h <= 480) or length != w * h:
        raise BadPacket(f"bad header: {w}x{h}, length {length}")
    pixels = read_exact(read, length, deadline)
    (crc,) = struct.unpack("<I", read_exact(read, 4, deadline))
    if zlib.crc32(pixels) != crc:
        raise BadPacket("CRC mismatch: picture damaged during transfer")
    return w, h, pixels, time.monotonic() - t0


def save_gray_png(path, w, h, pixels):
    """Write an 8-bit grayscale PNG with the standard library only."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    raw = b"".join(b"\x00" + pixels[y * w:(y + 1) * w] for y in range(h))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def describe(pixels):
    lo, hi = min(pixels), max(pixels)
    msg = f"brightness avg {sum(pixels) / len(pixels):.0f}, min {lo}, max {hi}"
    if lo == hi:
        msg += "  <- every pixel is the same: data pins may not be connected"
    return msg


def main():
    ap = argparse.ArgumentParser(description="Receive VEO test pictures over Bluetooth.")
    ap.add_argument("--port", help="Bluetooth serial port of the ESP32")
    ap.add_argument("--list", action="store_true", help="list serial ports and exit")
    ap.add_argument("--out", type=Path, default=Path("pictures"))
    args = ap.parse_args()

    try:
        import serial
        from serial.tools import list_ports
    except ImportError:
        print("pyserial is missing. Run: pip install pyserial")
        return 2

    if args.list or not args.port:
        ports = list(list_ports.comports())
        for p in ports:
            print(f"  {p.device}\t{p.description}")
        if not ports:
            print("  (no serial ports found)")
        if not args.list:
            print("\nRun again with --port <port>. Not listed? Pair \"VEO-Test\" first.")
        return 0 if args.list else 2

    try:
        link = serial.Serial(args.port, timeout=0.5)
    except serial.SerialException as e:
        print(f"Cannot open {args.port}: {e}")
        print("Is the ESP32 powered and paired? On Windows use the 'Outgoing' COM port.")
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    stop = threading.Event()
    print(f"Connected to {args.port}.")
    print("Commands: Enter or c = picture, b = color bars, p = test pattern, q = quit")

    def keyboard():
        for line in sys.stdin:
            cmd = (line.strip() or "c")[0].lower()
            if cmd == "q":
                break
            if cmd in "cbpi":
                link.write(cmd.encode())
                print({"c": "-> picture requested", "b": "-> color-bar picture requested",
                       "p": "-> test pattern requested", "i": "-> info (shown in the ESP32 USB monitor)"}[cmd])
        stop.set()

    threading.Thread(target=keyboard, daemon=True).start()
    count = 0
    try:
        while not stop.is_set():
            try:
                pkt = read_packet(link.read)
            except BadPacket as e:
                print(f"[FAIL] {e}")
                continue
            if pkt is None:
                continue
            w, h, pixels, secs = pkt
            count += 1
            path = args.out / f"picture_{count:03d}_{time.strftime('%H%M%S')}.png"
            save_gray_png(path, w, h, pixels)
            print(f"[OK] picture {count}: {w}x{h}, {len(pixels):,} bytes in {secs:.2f} s "
                  f"({len(pixels) / 1024 / max(secs, 1e-6):.1f} KB/s), CRC ok")
            print(f"     {describe(pixels)}")
            print(f"     saved {path.resolve()}")
    except KeyboardInterrupt:
        pass
    except serial.SerialException as e:
        print(f"Bluetooth link lost: {e}")
        return 1
    print(f"Done. {count} picture(s) received.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
