"""Provider choice (Claude first, Gemini backup) and fallback behaviour. Offline: no API calls."""
import pytest

from app.api import v1
from app.core.config import Settings
from app.services.ai_service import AiBadResponse, AiUnavailable, ModelReply, Verdict
from app.services.anthropic_provider import AnthropicProvider, FallbackProvider
from app.services.gemini_provider import GeminiProvider


class Fake:
    def __init__(self, result):
        self.result, self.calls = result, 0

    def generate(self, system, prompt):
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


OK = ModelReply("تمام", Verdict.answered, False, "fake")


def test_fallback_uses_first_working_provider():
    a, b = Fake(AiUnavailable("down")), Fake(OK)
    assert FallbackProvider([a, b]).generate("s", "p") is OK
    assert (a.calls, b.calls) == (1, 1)


def test_fallback_skips_bad_json_too():
    assert FallbackProvider([Fake(AiBadResponse("x")), Fake(OK)]).generate("s", "p") is OK


def test_fallback_raises_when_all_fail():
    with pytest.raises(AiUnavailable):
        FallbackProvider([Fake(AiUnavailable("a")), Fake(AiUnavailable("b"))]).generate("s", "p")


def _provider(monkeypatch, **env):
    monkeypatch.setattr(v1, "get_settings", lambda: Settings(_env_file=None, **env))
    v1.get_ai_provider.cache_clear()  # cached in the app; rebuild for each case
    try:
        return v1.get_ai_provider()
    finally:
        v1.get_ai_provider.cache_clear()


def test_no_keys_means_no_provider(monkeypatch):
    assert _provider(monkeypatch) is None


def test_gemini_only(monkeypatch):
    assert isinstance(_provider(monkeypatch, ai_api_key="g"), GeminiProvider)


def test_claude_only(monkeypatch):
    assert isinstance(_provider(monkeypatch, anthropic_api_key="c"), AnthropicProvider)


def test_both_keys_claude_first_gemini_backup(monkeypatch):
    p = _provider(monkeypatch, ai_api_key="g", anthropic_api_key="c")
    assert isinstance(p, FallbackProvider)
    assert [type(x) for x in p.providers] == [AnthropicProvider, GeminiProvider]
