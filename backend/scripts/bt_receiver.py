"""Receive pictures from the VEO glasses over Bluetooth and pass them to the backend.

The ESP32 (firmware IMAGE_LINK_BLUETOOTH=1) sends each frame over Classic Bluetooth serial
(SPP). This script reads it from the laptop's Bluetooth serial port, checks it, POSTs it to
the running backend (/api/v1/frames, same as the Wi-Fi path) and answers the glasses with
one line "VEO:<status>\\n". Packet format: see firmware/src/bluetooth/bt_link.h.

Usage (from backend/, with the backend running: uvicorn app.main:app):
    python -m scripts.bt_receiver --list                       # find the port
    python -m scripts.bt_receiver --port /dev/cu.VEO-Glasses   # macOS
    python -m scripts.bt_receiver --port COM7                  # Windows
Press Enter to make the glasses take a picture. --save DIR also writes each picture as PNG
(off by default: VEO does not keep images). Only statuses are printed, never the OCR text.
"""

import argparse
import json
import struct
import sys
import threading
import time
import urllib.error
import urllib.request
import zlib
from dataclasses import dataclass
from pathlib import Path

MAGIC = b"VEO1"
HEADER = struct.Struct("<4sHHBBHI")  # magic, width, height, format, lang, reserved, length
FORMATS = {1: ("gray8", 1), 2: ("rgb565_be", 2)}
LANGS = {0: "auto", 1: "en", 2: "ar"}
MAX_W, MAX_H = 640, 480  # same limits as the backend


class PacketError(ValueError):
    """A packet arrived but is invalid; the reason is safe to send back to the glasses."""


@dataclass
class Frame:
    width: int
    height: int
    fmt: str
    lang: str
    pixels: bytes


def _read_exact(read, n: int, deadline: float) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        if time.monotonic() > deadline:
            raise PacketError("timeout")
        chunk = read(n - len(buf))
        if chunk:
            buf.extend(chunk)
    return bytes(buf)


def read_packet(read, timeout_s: float = 30.0) -> Frame | None:
    """Wait for "VEO1", then read one packet. `read(n)` returns up to n bytes (b"" if idle).

    Returns None if nothing started; raises PacketError if a started packet is invalid.
    """
    window = b""
    while window != MAGIC:  # resynchronise on the magic, skipping noise
        b = read(1)
        if not b:
            return None
        window = (window + b)[-4:]
    deadline = time.monotonic() + timeout_s
    rest = _read_exact(read, HEADER.size - 4, deadline)
    _, w, h, fmt_id, lang_id, _, length = HEADER.unpack(MAGIC + rest)
    if fmt_id not in FORMATS:
        raise PacketError("bad_format")
    fmt, bpp = FORMATS[fmt_id]
    if not (0 < w <= MAX_W and 0 < h <= MAX_H):
        raise PacketError("bad_size")
    if length != w * h * bpp:
        raise PacketError("bad_length")
    pixels = _read_exact(read, length, deadline)
    (crc,) = struct.unpack("<I", _read_exact(read, 4, deadline))
    if zlib.crc32(pixels) != crc:
        raise PacketError("bad_crc")
    return Frame(w, h, fmt, LANGS.get(lang_id, "auto"), pixels)


def post_frame(frame: Frame, backend: str) -> str:
    """Send the frame to the backend; return the OCR status or 'error:<reason>'."""
    url = (f"{backend}/api/v1/frames?width={frame.width}&height={frame.height}"
           f"&format={frame.fmt}&lang={frame.lang}")
    req = urllib.request.Request(url, data=frame.pixels, method="POST",
                                 headers={"Content-Type": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read())
        return str(body.get("ocr", {}).get("status", "error:no_status"))
    except urllib.error.HTTPError as e:
        return f"error:http_{e.code}"
    except (urllib.error.URLError, TimeoutError, OSError):
        return "error:backend_unreachable"


def save_png(frame: Frame, folder: Path) -> Path:
    import cv2  # backend dependency; only needed with --save

    from app.schemas.frame import PixelFormat
    from app.services.image_processing import decode_frame

    img = decode_frame(frame.pixels, frame.width, frame.height, PixelFormat(frame.fmt))
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"veo_{time.strftime('%Y%m%d_%H%M%S')}_{frame.width}x{frame.height}.png"
    cv2.imwrite(str(path), img)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", help="Bluetooth serial port of the glasses")
    ap.add_argument("--list", action="store_true", help="list serial ports and exit")
    ap.add_argument("--backend", default="http://127.0.0.1:8000")
    ap.add_argument("--save", type=Path, help="also save each picture as PNG here (debug)")
    args = ap.parse_args()

    import serial
    from serial.tools import list_ports

    if args.list or not args.port:
        for p in list_ports.comports():
            print(f"{p.device}\t{p.description}")
        return 0 if args.list else 2

    link = serial.Serial(args.port, timeout=0.5)  # baud rate is ignored by Bluetooth serial
    lock = threading.Lock()
    print(f"[bt] listening on {args.port}. Press Enter (or BOOT on the glasses) to take a picture.")

    def keyboard():
        for _ in sys.stdin:
            with lock:
                link.write(b"c")

    threading.Thread(target=keyboard, daemon=True).start()
    while True:
        try:
            frame = read_packet(link.read)
            if frame is None:
                continue
            t0 = time.monotonic()
            status = post_frame(frame, args.backend)
            print(f"[bt] frame {frame.width}x{frame.height} {frame.fmt} lang={frame.lang}: "
                  f"{status} ({time.monotonic() - t0:.1f} s)")
            if args.save:
                print(f"[bt] saved {save_png(frame, args.save)}")
        except PacketError as e:
            status = f"error:{e}"
            print(f"[bt] bad packet: {e}")
        except serial.SerialException as e:
            print(f"[bt] link lost: {e}")
            return 1
        with lock:
            link.write(f"VEO:{status}\n".encode())


if __name__ == "__main__":
    sys.exit(main())
