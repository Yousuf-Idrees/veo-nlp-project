"""Online voice (edge-tts, mocked: no internet) with offline Piper fallback, + speech text."""
import time

import numpy as np
import pytest

from app.api import v1
from app.services import tts_service as T

PIPER_PCM = (np.full(50, 7, dtype="<i2"), 22050)


def service(monkeypatch, online):
    svc = T.TtsService("/x", {"en": "en_US-lessac-medium", "ar": "ar_JO-kareem-medium"}, 100,
                       online=online, online_timeout_s=0.2)

    class FakePiper:  # stands in for the Piper voice, records the text it got
        def synthesize(self, text, syn_config=None):
            class Chunk:
                sample_rate = PIPER_PCM[1]
                audio_int16_array = PIPER_PCM[0]
            svc.piper_text = text
            return [Chunk()]

    monkeypatch.setattr(svc, "_voice", lambda lang: FakePiper())
    return svc


@pytest.mark.parametrize("lang, voice", [("ar", "ar-EG-SalmaNeural"), ("en", "en-US-AvaNeural")])
def test_online_voice_used_when_it_works(monkeypatch, lang, voice):
    calls = []

    def edge_ok(text, v, timeout_s=5.0):
        calls.append((text, v, timeout_s))
        return np.ones(300, dtype="<i2"), 24000

    monkeypatch.setattr(T, "edge_speak", edge_ok)
    svc = service(monkeypatch, {lang: voice})
    pcm, rate = svc.synthesize("Coffee 50" if lang == "en" else "القهوة ب50", lang)
    assert (len(pcm), rate) == (300, 24000) and svc.last_engine == f"edge:{voice}"
    assert calls[0][1] == voice and calls[0][2] == 0.2
    if lang == "ar":
        assert calls[0][0] == "القهوة ب 50"  # same speech-text cleanup as Piper


@pytest.mark.parametrize("error", [T.TtsUnavailable("no internet"), OSError("dns"), ImportError("edge_tts")])
def test_any_online_error_falls_back_to_piper(monkeypatch, error):
    def broken(text, voice, timeout_s=5.0):
        raise error

    monkeypatch.setattr(T, "edge_speak", broken)
    svc = service(monkeypatch, {"ar": "ar-EG-SalmaNeural"})
    pcm, rate = svc.synthesize("أهلا", "ar")
    assert rate == 22050 and len(pcm) == 50 and svc.last_engine == "piper:ar_JO-kareem-medium"


def test_slow_online_voice_times_out_to_piper(monkeypatch):
    """Real edge_speak timeout logic, with a fake edge_tts that hangs (no network)."""
    import sys
    import types

    class Hanging:
        def __init__(self, text, voice):
            pass

        async def save(self, path):
            import asyncio
            await asyncio.sleep(10)

    monkeypatch.undo()  # removes conftest's offline stub -> the real edge_speak runs
    monkeypatch.setitem(sys.modules, "edge_tts", types.SimpleNamespace(Communicate=Hanging))
    svc = service(monkeypatch, {"ar": "ar-EG-SalmaNeural"})
    t = time.time()
    pcm, rate = svc.synthesize("أهلا", "ar")
    assert time.time() - t < 2 and rate == 22050 and svc.last_engine.startswith("piper:")


def test_piper_only_when_no_online_voice(monkeypatch):
    def must_not_run(*a, **k):
        raise AssertionError("online voice called in piper mode")

    monkeypatch.setattr(T, "edge_speak", must_not_run)
    svc = service(monkeypatch, {})
    assert svc.synthesize("hello", "en")[1] == 22050 and svc.last_engine == "piper:en_US-lessac-medium"


def test_settings_choose_engine_per_language(monkeypatch):
    from app.core.config import Settings

    s = Settings(tts_en_engine="piper", tts_ar_engine="edge", tts_ar_edge_voice="ar-EG-ShakirNeural",
                 tts_online_timeout_s=3)
    monkeypatch.setattr(v1, "get_settings", lambda: s)
    v1.get_tts_service.cache_clear()
    try:
        svc = v1.get_tts_service()
        assert svc.online == {"ar": "ar-EG-ShakirNeural"} and svc.online_timeout_s == 3
    finally:
        v1.get_tts_service.cache_clear()


@pytest.mark.parametrize(
    "raw, spoken",
    [
        ("المية ب30 ponds.", "المية ب 30 جنيه."),  # OCR misspelling + glued number
        ("القهوة بـ 50 EGP", "القهوة بـ 50 جنيه"),
        ("الفول ب١٥ جنيه", "الفول ب ١٥ جنيه"),  # Arabic digits stay together
        ("كشري ٤٥ جنيه", "كشري ٤٥ جنيه"),
    ],
)
def test_arabic_speech_prices(raw, spoken):
    assert T.speech_text(raw, "ar") == spoken


def test_english_speech_keeps_currency_words():
    assert T.speech_text("Coffee 50 pounds", "en") == "Coffee 50 pounds"
