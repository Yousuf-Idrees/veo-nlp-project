"""Validate and decode raw camera frames (no JPEG/PNG: raw pixels only)."""

import numpy as np

from app.core.errors import ApiError
from app.schemas.frame import BYTES_PER_PIXEL, PixelFormat


def validate_frame(
    data: bytes, width: int, height: int, fmt: PixelFormat, max_w: int, max_h: int
) -> None:
    if not (1 <= width <= max_w and 1 <= height <= max_h):
        raise ApiError(
            422,
            "invalid_dimensions",
            f"width/height must be within 1..{max_w} x 1..{max_h}, got {width}x{height}",
        )
    if not data:
        raise ApiError(400, "empty_body", "request body is empty")
    expected = width * height * BYTES_PER_PIXEL[fmt]
    if len(data) != expected:
        raise ApiError(
            400,
            "size_mismatch",
            f"{width}x{height} {fmt.value} needs {expected} bytes, got {len(data)}",
        )


def decode_frame(data: bytes, width: int, height: int, fmt: PixelFormat) -> np.ndarray:
    """Return uint8 array: (h, w) for gray8, (h, w, 3) BGR for RGB565 (OpenCV order)."""
    if fmt is PixelFormat.gray8:
        return np.frombuffer(data, dtype=np.uint8).reshape(height, width).copy()

    dtype = ">u2" if fmt is PixelFormat.rgb565_be else "<u2"
    px = np.frombuffer(data, dtype=dtype).reshape(height, width).astype(np.uint16)
    r5 = (px >> 11) & 0x1F
    g6 = (px >> 5) & 0x3F
    b5 = px & 0x1F
    # Expand to 8 bits by bit replication so 0 -> 0 and max -> 255.
    r = (r5 << 3) | (r5 >> 2)
    g = (g6 << 2) | (g6 >> 4)
    b = (b5 << 3) | (b5 >> 2)
    return np.stack([b, g, r], axis=-1).astype(np.uint8)


def encode_rgb565(bgr: np.ndarray, big_endian: bool = True) -> bytes:
    """BGR uint8 image -> raw RGB565 bytes. Used by tests to build stand-in frames."""
    b = bgr[..., 0].astype(np.uint16) >> 3
    g = bgr[..., 1].astype(np.uint16) >> 2
    r = bgr[..., 2].astype(np.uint16) >> 3
    px = (r << 11) | (g << 5) | b
    return px.astype(">u2" if big_endian else "<u2").tobytes()
