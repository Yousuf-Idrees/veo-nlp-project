"""Handwritten zeros that OCR reads as the letter o ("7o" -> "70")."""
import pytest

from app.services.ocr_service import fix_zeros


@pytest.mark.parametrize(
    "raw, fixed",
    [
        ("cake 7o pounds", "cake 70 pounds"),
        ("1o5 EGP", "105 EGP"),
        ("7o.5o", "70.50"),
        ("room 2O1", "room 201"),
        ("10oz", "10oz"),  # unit stuck to the number: leave it
        ("O2", "O2"),  # starts with a letter: leave it
        ("Hello 50", "Hello 50"),
    ],
)
def test_fix_zeros(raw, fixed):
    assert fix_zeros(raw) == fixed
