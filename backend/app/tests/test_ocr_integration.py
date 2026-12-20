"""Real PaddleOCR through the API on SIMULATED 320x240 gray frames (OV7670-like).

Slow on first run: models load (~10 s cached, ~60 s first download to ~/.paddlex).
Expectations mirror measured results in docs/testing.md.
"""

import pytest

from app.tests.conftest import FIXTURES, load_degraded


def upload(client, stem: str, lang: str):
    body = load_degraded(FIXTURES / f"{stem}.jpg", 320, 240, gray=True).tobytes()
    r = client.post(
        "/api/v1/frames",
        params={"width": 320, "height": 240, "format": "gray8", "lang": lang},
        content=body,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r.status_code == 200, r.text
    return r.json()["ocr"]


def truth(stem: str) -> str:
    return " ".join((FIXTURES / f"{stem}.txt").read_text(encoding="utf-8").split())


@pytest.mark.parametrize(
    "stem,lang",
    [
        ("en_sign_01", "en"),
        ("en_page_01", "en"),  # numbers + date must be exact
        ("en_receipt_01", "en"),  # skewed, two columns, amounts
        ("ar_sign_01", "ar"),
        ("ar_menu_01", "ar"),  # light on dark, Arabic-Indic prices
    ],
)
def test_reads_exactly(real_client, stem, lang):
    ocr = upload(real_client, stem, lang)
    assert ocr["status"] == "ok"
    assert " ".join(ocr["text"].split()) == truth(stem)


def test_no_text(real_client):
    ocr = upload(real_client, "none_notext_01", "en")
    assert ocr["status"] == "no_text"
    assert ocr["text"] == ""


def test_blurry_is_low_quality_not_a_guess(real_client):
    ocr = upload(real_client, "en_blurry_01", "en")
    assert ocr["status"] == "low_quality"
    assert ocr["text"] == ""


@pytest.mark.parametrize(
    "stem,expected_lang",
    [
        ("en_sign_01", "en"),
        ("en_page_01", "en"),
        ("en_receipt_01", "en"),
        ("ar_sign_01", "ar"),
        ("ar_menu_01", "ar"),
    ],
)
def test_auto_language_reads_exactly(real_client, stem, expected_lang):
    """lang=auto: VEO's language ID picks the OCR model; text must match ground truth."""
    body = load_degraded(FIXTURES / f"{stem}.jpg", 320, 240, gray=True).tobytes()
    r = real_client.post(
        "/api/v1/frames",
        params={"width": 320, "height": 240, "format": "gray8", "lang": "auto"},
        content=body,
        headers={"Content-Type": "application/octet-stream"},
    )
    ocr = r.json()["ocr"]
    assert (ocr["detected_lang"], ocr["lang"], ocr["status"]) == (expected_lang, expected_lang, "ok")
    assert " ".join(ocr["text"].split()) == truth(stem)
