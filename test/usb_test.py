"""Test the ESP32 over the USB cable (no Bluetooth). Usage: python usb_test.py [commands]
e.g. `python usb_test.py iPBC`  (P=test pattern, B=color bars, C=picture, i=info, r=restart camera)
Needs pyserial. Pictures are saved in pictures/."""
import glob, sys, time, zlib, struct
from pathlib import Path
import serial
from receive_picture import save_gray_png, describe

def main():
    cmds = sys.argv[1] if len(sys.argv) > 1 else "iPBC"
    ports = glob.glob("/dev/cu.usbserial*") + glob.glob("/dev/cu.wch*") + glob.glob("/dev/cu.SLAB*")
    if not ports:
        sys.exit("ESP32 not found on USB")
    s = serial.Serial(); s.port = ports[0]; s.baudrate = 921600; s.timeout = 0.2
    s.dtr = False; s.rts = False; s.open()
    s.rts = True; time.sleep(.15); s.rts = False   # restart the board
    buf = b""
    def text(b): print(b.decode("utf8", "replace"), end="", flush=True)
    end = time.time() + 12
    while time.time() < end and b"Commands:" not in buf:
        buf += s.read(4096)
    text(buf + s.read(4096))
    Path("pictures").mkdir(exist_ok=True)
    for c in cmds:
        print(f"\n>>> {c}"); s.write(c.encode()); buf = b""
        last = time.time(); wait = 4 if c in "irdt" else 12
        while time.time() - last < wait:
            d = s.read(4096)
            if d: buf += d; last = time.time()
            i = buf.find(b"VEO1")
            if i >= 0 and len(buf) >= i + 16:
                _, w, h, f, _, _, n = struct.unpack("<4sHHBBHI", buf[i:i+16])
                if len(buf) >= i + 20 + n:
                    px = buf[i+16:i+16+n]; ok = zlib.crc32(px) == struct.unpack("<I", buf[i+16+n:i+20+n])[0]
                    text(buf[:i]); text(buf[i+20+n:])
                    f = Path("pictures") / f"usb_{c}_{time.strftime('%H%M%S')}.png"; save_gray_png(f, w, h, px)
                    print(f"[PICTURE] {w}x{h} crc={'ok' if ok else 'BAD'} {describe(px)} -> {f}")
                    buf = b""; break
        text(buf)

main()
