"""Pure-logic OCR tests (no model): line grouping, RTL order, skew, status rules."""

import math

import numpy as np

from app.services.ocr_service import (
    OcrConfig,
    OcrLine,
    OcrStatus,
    Word,
    classify,
    group_lines,
    is_artifact,
    preprocess,
)


def w(text, x1, y1, x2, y2, conf=0.99):
    return Word(text, conf, np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], float))


def texts(lines):
    return [" ".join(x.text for x in ln) for ln in lines]


def test_ltr_grouping_and_order():
    words = [w("world", 60, 0, 100, 20), w("next", 0, 40, 40, 60), w("hello", 0, 2, 50, 22)]
    assert texts(group_lines(words, rtl=False)) == ["hello world", "next"]


def test_rtl_order():
    # Arabic reads right to left: the rightmost word comes first.
    words = [w("ممنوع", 200, 0, 260, 20), w("الوقوف", 100, 0, 180, 20), w("مخرج", 150, 50, 210, 70)]
    assert texts(group_lines(words, rtl=True)) == ["ممنوع الوقوف", "مخرج"]


def rotated(word: Word, deg: float) -> Word:
    a = math.radians(deg)
    r = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return Word(word.text, word.conf, word.quad @ r.T)


def test_skewed_two_column_rows():
    # Receipt-like: item left, price far right, rows 30px apart, rotated 8 degrees.
    # Without deskew the right column drifts into the next row.
    rows = [("Bread", "15.00"), ("Milk", "32.50"), ("Eggs", "85.00")]
    words = []
    for i, (item, price) in enumerate(rows):
        y = i * 30
        words += [w(item, 0, y, 60, y + 20), w(price, 300, y, 360, y + 20)]
    words = [rotated(x, 8) for x in words]
    assert texts(group_lines(words, rtl=False)) == ["Bread 15.00", "Milk 32.50", "Eggs 85.00"]


def test_artifact_filter():
    cfg = OcrConfig()
    assert is_artifact(w("1", 10, 0, 20, 100), frame_h=120, cfg=cfg)  # card edge
    assert not is_artifact(w("EXIT", 10, 0, 90, 100), frame_h=120, cfg=cfg)  # big sign
    assert not is_artifact(w("4", 10, 0, 18, 14), frame_h=120, cfg=cfg)  # small digit


def line(text, conf, h):
    return OcrLine(text, conf, [0, 0, 100, h])


def test_status_rules():
    cfg = OcrConfig(low_quality_conf=0.8, min_text_px=13)
    assert classify([], cfg)[0] is OcrStatus.no_text
    assert classify([line("abc", 0.95, 20)], cfg)[0] is OcrStatus.ok
    assert classify([line("abc", 0.5, 20)], cfg)[0] is OcrStatus.low_quality
    # Small text is unreliable even when the model is confident.
    assert classify([line("abc", 1.0, 20), line("tiny", 1.0, 9)], cfg)[0] is OcrStatus.low_quality


def test_preprocess_gray_to_bgr_and_upscale():
    out = preprocess(np.zeros((120, 160), np.uint8), OcrConfig(upscale=2))
    assert out.shape == (240, 320, 3)
