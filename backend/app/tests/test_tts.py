"""TTS: WAV format, real Piper speech (EN + AR), and the capture -> ask -> audio flow.

Real Piper runs here (fast, offline). Needs the voice files (see README); tests skip
with a clear reason if they are missing. Intelligibility is checked separately with
scripts/eval_tts.py (speech -> Whisper -> text).
"""

import io
import wave
from pathlib import Path

import numpy as np
import pytest

from app.core.config import Settings
from app.services.ocr_service import OcrLine, OcrResult, OcrStatus
from app.services.tts_service import TtsService, TtsUnavailable, to_wav

S = Settings()
VOICES = {"en": S.tts_voice_en, "ar": S.tts_voice_ar}
VOICE_DIR = Path(S.tts_voice_dir).expanduser()
have_voices = all((VOICE_DIR / f"{v}.onnx").exists() for v in VOICES.values())
needs_voices = pytest.mark.skipif(not have_voices, reason=f"Piper voices not in {VOICE_DIR}")


def read_wav(data: bytes):
    with wave.open(io.BytesIO(data)) as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), "<i2")
        return w.getframerate(), w.getnchannels(), w.getsampwidth(), pcm


def test_to_wav_resample_and_stereo():
    tone = (np.sin(np.arange(22050) * 2 * np.pi * 440 / 22050) * 8000).astype(np.int16)  # 1 s
    rate, ch, width, pcm = read_wav(to_wav(tone, 22050, 16000, 1))
    assert (rate, ch, width) == (16000, 1, 2)
    assert abs(len(pcm) - 16000) <= 2  # still 1 second
    rate, ch, width, pcm = read_wav(to_wav(tone, 22050, 44100, 2))
    assert (rate, ch) == (44100, 2)
    assert abs(len(pcm) // 2 - 44100) <= 2
    assert np.array_equal(pcm[0::2], pcm[1::2])  # L == R


@needs_voices
@pytest.mark.parametrize(
    "lang,text",
    [("en", "The 1 liter of milk was 32.50 EGP."), ("ar", "سعر الفول ١٥ جنيه.")],
)
def test_real_speech_is_not_silence(lang, text):
    tts = TtsService(VOICE_DIR, VOICES, 3000)
    rate, ch, _, pcm = read_wav(tts.wav(text, lang, 16000, 1))
    seconds = len(pcm) / rate
    rms = float(np.sqrt(np.mean(pcm.astype(np.float64) ** 2)))
    assert 1.0 < seconds < 8.0
    assert rms > 300  # real signal, not silence (int16 full scale = 32767)


def test_missing_voice_is_clear_error(tmp_path):
    with pytest.raises(TtsUnavailable):
        TtsService(tmp_path, VOICES, 3000).wav("hello", "en")


def test_text_limits():
    tts = TtsService(VOICE_DIR, VOICES, 10)
    with pytest.raises(ValueError):
        tts.wav("   ", "en")
    with pytest.raises(ValueError):
        tts.wav("x" * 11, "en")


# --- API flow (OCR stubbed; real TTS) ---

def capture(client, stub_ocr, text="EXIT", lang="en", status=OcrStatus.ok):
    stub_ocr.next = OcrResult(status, text if status is OcrStatus.ok else "",
                              [OcrLine(text, 0.99, [0, 0, 10, 20])])
    r = client.post("/api/v1/frames", params={"width": 160, "height": 120, "format": "gray8",
                    "lang": lang}, content=bytes(160 * 120),
                    headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 200


@needs_voices
def test_ask_then_audio_then_repeat(client, stub_ocr):
    capture(client, stub_ocr, "EMERGENCY EXIT")
    j = client.post("/api/v1/ask", json={"task": "read"}).json()
    assert j["audio_url"] == f"/api/v1/audio/{j['answer_id']}"
    first = client.get(j["audio_url"])
    assert first.status_code == 200 and first.headers["content-type"] == "audio/wav"
    assert read_wav(first.content)[:2] == (16000, 1)
    again = client.get(j["audio_url"])  # repeat
    assert again.status_code == 200 and again.content == first.content


@needs_voices
def test_arabic_answer_audio_44k_stereo(client, stub_ocr):
    capture(client, stub_ocr, "مخرج الطوارئ", lang="ar")
    j = client.post("/api/v1/ask", json={"task": "read"}).json()
    r = client.get(j["audio_url"], params={"sample_rate": 44100, "channels": 2})
    assert r.status_code == 200 and read_wav(r.content)[:2] == (44100, 2)


@needs_voices
def test_recapture_message_has_audio(client, stub_ocr):
    capture(client, stub_ocr, status=OcrStatus.low_quality)
    j = client.post("/api/v1/ask", json={"task": "explain", "answer_lang": "ar"}).json()
    assert j["needs_recapture"]
    assert client.get(j["audio_url"]).status_code == 200


def test_old_answer_audio_is_gone(client, stub_ocr):
    capture(client, stub_ocr)
    old = client.post("/api/v1/ask", json={"task": "read"}).json()["audio_url"]
    client.post("/api/v1/ask", json={"task": "read"})  # newer answer replaces it
    r = client.get(old)
    assert r.status_code == 404 and r.json()["error"]["code"] == "audio_not_found"


def test_bad_audio_format(client, stub_ocr):
    capture(client, stub_ocr)
    url = client.post("/api/v1/ask", json={"task": "read"}).json()["audio_url"]
    r = client.get(url, params={"sample_rate": 8000})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_audio_format"


def test_voices_missing_is_503(client, stub_ocr, tmp_path):
    from app.api.v1 import get_tts_service
    from app.main import app

    app.dependency_overrides[get_tts_service] = lambda: TtsService(tmp_path, VOICES, 3000)
    capture(client, stub_ocr)
    url = client.post("/api/v1/ask", json={"task": "read"}).json()["audio_url"]
    r = client.get(url)
    assert r.status_code == 503 and r.json()["error"]["code"] == "tts_not_ready"


def test_speech_text_keeps_digits_and_adds_pauses():
    from app.services.tts_service import speech_text

    assert speech_text("Expiry: 20/01/2027") == "Expiry: 20, 01, 2027"
    assert speech_text("EXIT\nKeep clear") == "EXIT, Keep clear"
    assert speech_text("مخرج\nممنوع") == "مخرج، ممنوع"
    assert speech_text("Total 132.50 EGP") == "Total 132.50 EGP"  # numbers untouched


def test_arabic_speech_keeps_percent_and_decimal():
    from app.services.tts_service import speech_text

    assert speech_text("خصم ٢٠٪", "ar") == "خصم ٢٠ بالمئة"
    assert speech_text("طبيعي 100%", "ar") == "طبيعي 100 بالمئة"
    assert speech_text("١٢٫٥ كغ", "ar") == "١٢.٥ كغ"
    assert speech_text("100% Natural", "en") == "100% Natural"  # English voice says "percent"


@needs_voices
def test_arabic_percent_and_decimal_are_actually_spoken():
    """Phoneme-level check: the meaning-carrying words are really in the speech."""
    from piper import PiperVoice

    from app.services.tts_service import speech_text

    v = PiperVoice.load(str(VOICE_DIR / f"{VOICES['ar']}.onnx"))

    def ph(t):
        return "".join("".join(s) for s in v.phonemize(speech_text(t, "ar")))

    assert "lmˈiʔa" in ph("خصم ٢٠٪")  # "bil-mi'a" = percent
    assert "aːs̪il" in ph("١٢٫٥")  # "faasil" = decimal point (stress mark varies)
