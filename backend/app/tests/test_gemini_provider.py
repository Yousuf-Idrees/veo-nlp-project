"""Gemini adapter fallback logic with the SDK call replaced (no network)."""

import pytest
from google.genai import errors

from app.services.ai_service import AiQuotaExceeded, AiUnavailable, Verdict
from app.services.gemini_provider import GeminiProvider


class _Resp:
    text = '{"answer": "ok", "verdict": "answered", "sensitive": false}'


def provider(outcomes):
    """outcomes: per model, an exception to raise or None for success."""
    p = GeminiProvider("test-key", [f"m{i}" for i in range(len(outcomes))], 1.0)
    calls = []

    def fake_generate(model, contents, config):
        calls.append(model)
        err = outcomes[int(model[1:])]
        if err:
            raise err
        return _Resp()

    p._client.models.generate_content = fake_generate  # TEST-ONLY stub of the SDK call
    return p, calls


def server_err(code):
    return errors.ServerError(code, {"error": {"code": code, "status": "UNAVAILABLE", "message": "x"}})


def client_err(code, status):
    return errors.ClientError(code, {"error": {"code": code, "status": status, "message": "x"}})


def test_falls_back_on_5xx_and_429():
    p, calls = provider([server_err(503), client_err(429, "RESOURCE_EXHAUSTED"), None])
    r = p.generate("sys", "prompt")
    assert (r.model, r.verdict, calls) == ("m2", Verdict.answered, ["m0", "m1", "m2"])


def test_all_quota_is_quota_error():
    p, _ = provider([client_err(429, "RESOURCE_EXHAUSTED")] * 2)
    with pytest.raises(AiQuotaExceeded):
        p.generate("sys", "prompt")


def test_mixed_failures_is_unavailable_not_quota():
    p, _ = provider([client_err(429, "RESOURCE_EXHAUSTED"), server_err(504)])
    with pytest.raises(AiUnavailable) as e:
        p.generate("sys", "prompt")
    assert not isinstance(e.value, AiQuotaExceeded)


def test_bad_key_stops_immediately():
    p, calls = provider([client_err(400, "INVALID_ARGUMENT"), None])
    with pytest.raises(AiUnavailable):
        p.generate("sys", "prompt")
    assert calls == ["m0"]
