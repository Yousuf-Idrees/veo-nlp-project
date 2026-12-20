"""HTTP-level tests for /api/v1. Frames are SIMULATED from stand-in fixtures."""

import pytest

from app.services.image_processing import encode_rgb565
from app.tests.conftest import FIXTURE_IMAGES, load_degraded

OCTET = {"Content-Type": "application/octet-stream"}


def post(client, body: bytes, width: int, height: int, fmt: str):
    return client.post(
        "/api/v1/frames",
        params={"width": width, "height": height, "format": fmt},
        content=body,
        headers=OCTET,
    )


def err_code(resp) -> str:
    return resp.json()["error"]["code"]


def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.parametrize("path", FIXTURE_IMAGES, ids=lambda p: p.stem)
def test_upload_rgb565_qqvga(client, path):
    body = encode_rgb565(load_degraded(path, 160, 120, gray=False), big_endian=True)
    r = post(client, body, 160, 120, "rgb565_be")
    assert r.status_code == 200, r.text
    j = r.json()
    assert (j["width"], j["height"], j["pixel_format"]) == (160, 120, "rgb565_be")
    assert j["received_bytes"] == 160 * 120 * 2
    assert j["decoded_channels"] == 3
    assert len(j["frame_id"]) == 32


def test_upload_gray_qvga(client):
    body = load_degraded(FIXTURE_IMAGES[0], 320, 240, gray=True).tobytes()
    r = post(client, body, 320, 240, "gray8")
    assert r.status_code == 200, r.text
    assert r.json()["decoded_channels"] == 1


def test_frame_ids_unique(client):
    body = bytes(160 * 120)
    ids = {post(client, body, 160, 120, "gray8").json()["frame_id"] for _ in range(3)}
    assert len(ids) == 3


def test_size_mismatch(client):
    r = post(client, bytes(160 * 120), 160, 120, "rgb565_be")  # half the needed bytes
    assert r.status_code == 400
    assert err_code(r) == "size_mismatch"


def test_empty_body(client):
    r = post(client, b"", 160, 120, "gray8")
    assert r.status_code == 400
    assert err_code(r) == "empty_body"


def test_unsupported_format(client):
    r = post(client, bytes(160 * 120), 160, 120, "jpeg")
    assert r.status_code == 422
    assert err_code(r) == "invalid_request"


@pytest.mark.parametrize("w,h", [(0, 120), (160, 0), (-1, 120), (641, 480), (640, 481)])
def test_invalid_dimensions(client, w, h):
    r = post(client, b"\x00" * 16, w, h, "gray8")
    assert r.status_code == 422
    assert err_code(r) == "invalid_dimensions"


def test_missing_params(client):
    r = client.post("/api/v1/frames", content=b"\x00", headers=OCTET)
    assert r.status_code == 422
    assert err_code(r) == "invalid_request"


def test_oversize_body(client):
    r = post(client, bytes(640 * 480 * 2 + 1), 640, 480, "rgb565_be")
    assert r.status_code == 413
    assert err_code(r) == "payload_too_large"


def test_max_size_accepted(client):
    r = post(client, bytes(640 * 480 * 2), 640, 480, "rgb565_le")
    assert r.status_code == 200, r.text
