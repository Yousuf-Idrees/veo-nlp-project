"""Decode correctness on SIMULATED frames built from stand-in fixtures."""

import numpy as np
import pytest

from app.schemas.frame import PixelFormat
from app.services.image_processing import decode_frame, encode_rgb565
from app.tests.conftest import FIXTURE_IMAGES, load_degraded


def test_fixtures_present():
    assert len(FIXTURE_IMAGES) == 10


def test_rgb565_known_pixels():
    # Pure red, green, blue, white, black in big-endian RGB565.
    raw = bytes.fromhex("F800" "07E0" "001F" "FFFF" "0000")
    out = decode_frame(raw, 5, 1, PixelFormat.rgb565_be)[0]
    assert out.tolist() == [
        [0, 0, 255],  # BGR red
        [0, 255, 0],
        [255, 0, 0],
        [255, 255, 255],
        [0, 0, 0],
    ]


def test_byte_order_matters():
    raw = bytes.fromhex("F800")  # red if BE; if read LE it's 0x00F8 -> blue-ish
    be = decode_frame(raw, 1, 1, PixelFormat.rgb565_be)[0, 0].tolist()
    le = decode_frame(raw, 1, 1, PixelFormat.rgb565_le)[0, 0].tolist()
    assert be == [0, 0, 255]
    assert le != be


@pytest.mark.parametrize("path", FIXTURE_IMAGES, ids=lambda p: p.stem)
@pytest.mark.parametrize("big_endian", [True, False], ids=["be", "le"])
def test_rgb565_roundtrip_qqvga(path, big_endian):
    img = load_degraded(path, 160, 120, gray=False)
    fmt = PixelFormat.rgb565_be if big_endian else PixelFormat.rgb565_le
    out = decode_frame(encode_rgb565(img, big_endian), 160, 120, fmt)
    assert out.shape == (120, 160, 3)
    # RGB565 quantization error: <=7 for R/B (5 bits), <=3 for G (6 bits).
    diff = np.abs(out.astype(int) - img.astype(int))
    assert diff[..., [0, 2]].max() <= 7
    assert diff[..., 1].max() <= 3


@pytest.mark.parametrize("path", FIXTURE_IMAGES, ids=lambda p: p.stem)
def test_gray8_roundtrip_qvga(path):
    img = load_degraded(path, 320, 240, gray=True)
    out = decode_frame(img.tobytes(), 320, 240, PixelFormat.gray8)
    assert out.shape == (240, 320)
    assert np.array_equal(out, img)
