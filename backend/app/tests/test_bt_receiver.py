"""Bluetooth packet parsing (scripts/bt_receiver.py). Offline: no Bluetooth or backend needed."""

import io
import struct
import zlib

import pytest

from scripts.bt_receiver import HEADER, PacketError, read_packet


def packet(w=4, h=2, fmt=1, lang=2, pixels=None, crc=None, length=None):
    bpp = 1 if fmt == 1 else 2
    pixels = bytes(i % 256 for i in range(w * h * bpp)) if pixels is None else pixels
    length = len(pixels) if length is None else length
    crc = zlib.crc32(pixels) if crc is None else crc
    return HEADER.pack(b"VEO1", w, h, fmt, lang, 0, length) + pixels + struct.pack("<I", crc)


def reader(data: bytes):
    return io.BytesIO(data).read


def test_valid_gray_packet():
    f = read_packet(reader(packet()))
    assert (f.width, f.height, f.fmt, f.lang) == (4, 2, "gray8", "ar")
    assert f.pixels == bytes(range(8))


def test_rgb565_and_resync_after_noise():
    f = read_packet(reader(b"\x00garbageVE" + packet(fmt=2, lang=0)))
    assert (f.fmt, f.lang, len(f.pixels)) == ("rgb565_be", "auto", 16)


def test_idle_link_returns_none():
    assert read_packet(reader(b"")) is None


@pytest.mark.parametrize(
    "kwargs,reason",
    [
        ({"crc": 0}, "bad_crc"),
        ({"fmt": 9}, "bad_format"),
        ({"w": 0}, "bad_size"),
        ({"w": 700}, "bad_size"),
        ({"length": 7, "pixels": bytes(7)}, "bad_length"),
    ],
)
def test_invalid_packets_are_rejected(kwargs, reason):
    with pytest.raises(PacketError, match=reason):
        read_packet(reader(packet(**kwargs)))


def test_truncated_packet_times_out():
    with pytest.raises(PacketError, match="timeout"):
        read_packet(reader(packet()[:-3]), timeout_s=0.05)


def test_crc_matches_firmware_algorithm():
    # Same bitwise CRC-32 as firmware/src/bluetooth/bt_link.cpp.
    def fw_crc(data):
        crc = 0xFFFFFFFF
        for b in data:
            crc ^= b
            for _ in range(8):
                crc = (crc >> 1) ^ (0xEDB88320 & -(crc & 1))
        return ~crc & 0xFFFFFFFF

    data = bytes(range(256)) * 3
    assert fw_crc(data) == zlib.crc32(data)
