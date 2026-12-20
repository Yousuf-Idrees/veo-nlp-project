"""VEO Bluetooth link test: receive pictures from the glasses and save them as PNG.

Standalone on purpose: needs ONLY Python 3.10+ and pyserial (pip install pyserial).
No backend, no OCR. Use it to check, before anything else, that:
  1. the laptop sees the ESP32 ("VEO-Glasses") as a Bluetooth serial port,
  2. a whole picture arrives intact (size + CRC-32 check),
  3. the picture looks right (open the saved PNG),
  4. how fast the transfer is.

Steps:
  1. Flash the firmware (IMAGE_LINK_BLUETOOTH 1) and pair the laptop with "VEO-Glasses".
  2. python bt_link_test.py --list                 -> find the port
  3. python bt_link_test.py --port /dev/cu.VEO-Glasses     (Windows: --port COM7)
  4. Press Enter here (or BOOT on the board) to take a picture. Ctrl+C to stop.

Packet sent by the ESP32 (firmware/src/bluetooth/bt_link.h), little-endian:
  "VEO1" | width u16 | height u16 | format u8 (1=gray8, 2=rgb565_be) | lang u8 | reserved u16
  | payload length u32 | payload | CRC-32 of payload u32
We answer "VEO:ok\\n" so the glasses don't wait for their timeout (they print "text read";
in this test that only means "picture received").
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
FORMATS = {1: ("gray8", 1), 2: ("rgb565_be", 2)}


class BadPacket(Exception):
    pass


# ----------------------------------------------------------------------------- receiving
def read_exact(read, n, deadline):
    buf = bytearray()
    while len(buf) < n:
        if time.monotonic() > deadline:
            raise BadPacket(f"timeout: got {len(buf)} of {n} bytes")
        chunk = read(n - len(buf))
        if chunk:
            buf.extend(chunk)
    return bytes(buf)


def read_packet(read, timeout_s=30.0):
    """Return (width, height, fmt, pixels, seconds) or None if the link is idle."""
    window = b""
    while window != MAGIC:  # skip any noise until the start marker
        b = read(1)
        if not b:
            return None
        window = (window + b)[-4:]
    t0 = time.monotonic()
    deadline = t0 + timeout_s
    _, w, h, fmt_id, _lang, _, length = HEADER.unpack(MAGIC + read_exact(read, HEADER.size - 4, deadline))
    if fmt_id not in FORMATS:
        raise BadPacket(f"unknown format id {fmt_id}")
    fmt, bpp = FORMATS[fmt_id]
    if not (0 < w <= 640 and 0 < h <= 480):
        raise BadPacket(f"bad size {w}x{h}")
    if length != w * h * bpp:
        raise BadPacket(f"length {length} != {w}x{h}x{bpp}")
    pixels = read_exact(read, length, deadline)
    (crc,) = struct.unpack("<I", read_exact(read, 4, deadline))
    if zlib.crc32(pixels) != crc:
        raise BadPacket("CRC mismatch: picture damaged in transfer")
    return w, h, fmt, pixels, time.monotonic() - t0


# ----------------------------------------------------------------------------- saving (pure Python PNG)
def to_rgb(pixels, fmt, little_endian=False):
    if fmt == "gray8":
        return bytes(v for p in pixels for v in (p, p, p))
    out = bytearray()
    for i in range(0, len(pixels), 2):
        hi, lo = (pixels[i + 1], pixels[i]) if little_endian else (pixels[i], pixels[i + 1])
        v = (hi << 8) | lo
        r, g, b = (v >> 11) & 0x1F, (v >> 5) & 0x3F, v & 0x1F
        out += bytes(((r * 255) // 31, (g * 255) // 63, (b * 255) // 31))
    return bytes(out)


def write_png(path, w, h, rgb):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    raw = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    Path(path).write_bytes(png)


def stats(pixels, fmt):
    vals = pixels if fmt == "gray8" else pixels[::2]
    n = len(vals)
    mean = sum(vals) / n
    return f"brightness mean {mean:.0f}/255, min {min(vals)}, max {max(vals)}" + (
        "  <- all one value: camera may not be sending real data" if min(vals) == max(vals) else "")


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Receive VEO pictures over Bluetooth and save PNGs.")
    ap.add_argument("--port", help="Bluetooth serial port of the glasses")
    ap.add_argument("--list", action="store_true", help="list serial ports and exit")
    ap.add_argument("--out", type=Path, default=Path("bt_test_pictures"), help="folder for PNGs")
    args = ap.parse_args()

    try:
        import serial
        from serial.tools import list_ports
    except ImportError:
        print("pyserial is missing: pip install pyserial")
        return 2

    if args.list or not args.port:
        ports = list(list_ports.comports())
        for p in ports:
            print(f"  {p.device}\t{p.description}")
        if not ports:
            print("  (no serial ports found)")
        if not args.port and not args.list:
            print("\nGive one with --port. If VEO-Glasses is missing: pair it first in Bluetooth settings.")
        return 0 if args.list else 2

    try:
        link = serial.Serial(args.port, timeout=0.5)  # baud rate doesn't matter for Bluetooth serial
    except serial.SerialException as e:
        print(f"Cannot open {args.port}: {e}\nIs the ESP32 on, paired, and not opened by another program?")
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    print(f"Connected to {args.port}. Press Enter (or BOOT on the board) to take a picture. Ctrl+C stops.")

    def keyboard():
        for _ in sys.stdin:
            with lock:
                link.write(b"c")
            print("-> asked the glasses for a picture")

    threading.Thread(target=keyboard, daemon=True).start()
    count = 0
    try:
        while True:
            try:
                pkt = read_packet(link.read)
            except BadPacket as e:
                print(f"[FAIL] {e}")
                with lock:
                    link.write(b"VEO:error:bad_packet\n")
                continue
            if pkt is None:
                continue
            w, h, fmt, pixels, secs = pkt
            count += 1
            with lock:
                link.write(b"VEO:ok\n")
            stamp = time.strftime("%H%M%S")
            path = args.out / f"pic_{count:03d}_{stamp}_{w}x{h}_{fmt}.png"
            write_png(path, w, h, to_rgb(pixels, fmt))
            print(f"[OK] picture {count}: {w}x{h} {fmt}, {len(pixels):,} B in {secs:.2f} s "
                  f"({len(pixels) / 1024 / max(secs, 1e-6):.1f} KB/s), CRC ok")
            print(f"     {stats(pixels, fmt)}")
            print(f"     saved {path}")
            if fmt == "rgb565_be":  # byte order on real hardware is unverified: save the other one too
                alt = path.with_name(path.stem + "_swapped.png")
                write_png(alt, w, h, to_rgb(pixels, fmt, little_endian=True))
                print(f"     colors look wrong? compare {alt.name}")
    except KeyboardInterrupt:
        print(f"\nStopped. {count} picture(s) received.")
    except serial.SerialException as e:
        print(f"\nBluetooth link lost: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
