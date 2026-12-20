"""Shared test helpers. Fixture images are SIMULATED stand-ins, not OV7670 captures."""

from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.v1 import get_ai_provider, get_conversation_store, get_ocr_service
from app.core.config import Settings, get_settings
from app.main import app
from app.services.ai_service import ModelReply, Verdict
from app.services.conversation_service import ConversationStore
from app.services.ocr_service import OcrResult, OcrStatus

FIXTURES = Path(__file__).parent / "fixtures"
FIXTURE_IMAGES = sorted(FIXTURES.glob("*.jpg"))


def load_degraded(path: Path, width: int, height: int, gray: bool) -> np.ndarray:
    """Load a stand-in photo and shrink it to OV7670-like resolution."""
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    assert img is not None, f"cannot read {path}"
    img = cv2.resize(img, (width, height), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if gray else img


def _test_settings() -> Settings:
    # Fixed limits so a local .env cannot change test behavior.
    return Settings(max_frame_width=640, max_frame_height=480, max_frame_bytes=640 * 480 * 2)


class StubOcr:
    """TEST-ONLY stand-in so upload/ask flow tests don't load PaddleOCR.
    Real OCR is exercised in test_ocr_integration.py. Set .next to control the result."""

    def __init__(self):
        self.next = OcrResult(status=OcrStatus.no_text, text="")

    def read(self, image, lang, cfg=None):
        self.next.lang = lang.value
        return self.next

    def read_auto(self, image, cfg=None):
        """Mimics auto mode: language from the stub text (Arabic letters -> ar)."""
        from app.nlp.textutil import ARABIC_LETTER

        found = " ".join(ln.text for ln in self.next.lines)
        self.next.lang = "ar" if ARABIC_LETTER.search(found) else "en"
        self.next.detected_lang = self.next.lang if found else "unknown"
        return self.next


class FakeProvider:
    """TEST-ONLY AI provider: records prompts, returns a canned reply. Never used by the app.
    Real Gemini is exercised in test_ai_live.py (pytest -m live)."""

    def __init__(self, reply: ModelReply | None = None, error: Exception | None = None):
        self.reply = reply or ModelReply("fake answer", Verdict.answered, False, "fake-model")
        self.error = error
        self.calls: list[tuple[str, str]] = []

    def generate(self, system, prompt):
        self.calls.append((system, prompt))
        if self.error:
            raise self.error
        return self.reply


@pytest.fixture
def stub_ocr():
    return StubOcr()


@pytest.fixture
def fake_ai():
    return FakeProvider()


@pytest.fixture
def client(stub_ocr, fake_ai):
    """Client for upload/ask flow tests (OCR stubbed, AI faked, fresh context)."""
    store = ConversationStore(ttl_s=600, max_turns=6)
    app.dependency_overrides[get_settings] = _test_settings
    app.dependency_overrides[get_ocr_service] = lambda: stub_ocr
    app.dependency_overrides[get_ai_provider] = lambda: fake_ai
    app.dependency_overrides[get_conversation_store] = lambda: store
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def real_client():
    """Client with the real PaddleOCR service and real AI provider (both cached across
    tests by lru_cache, so models load once). Fresh conversation context per test."""
    store = ConversationStore(ttl_s=600, max_turns=6)
    app.dependency_overrides[get_settings] = _test_settings
    app.dependency_overrides[get_conversation_store] = lambda: store
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def no_online_voice(monkeypatch):
    """Tests never reach the internet: the online voice (edge-tts) always 'fails', so TTS
    falls back to offline Piper. Tests that need edge-tts mock edge_speak themselves."""
    from app.services import tts_service

    def offline(text, voice, timeout_s=5.0):
        raise tts_service.TtsUnavailable("network disabled in tests")

    monkeypatch.setattr(tts_service, "edge_speak", offline)
