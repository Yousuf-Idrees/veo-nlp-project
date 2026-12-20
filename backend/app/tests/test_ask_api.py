"""/api/v1/ask flow: capture -> ask -> follow-up. OCR stubbed, AI faked (TEST-ONLY)."""

from app.services.ai_service import AiQuotaExceeded, AiUnavailable
from app.services.ocr_service import OcrLine, OcrResult, OcrStatus

OCTET = {"Content-Type": "application/octet-stream"}


def capture(client, stub_ocr, status=OcrStatus.ok, text="TOTAL 132.50 EGP", lang="en"):
    stub_ocr.next = OcrResult(status, text if status is OcrStatus.ok else "",
                              [OcrLine(text, 0.99, [0, 0, 10, 20])] if text else [])
    r = client.post(
        "/api/v1/frames",
        params={"width": 160, "height": 120, "format": "gray8", "lang": lang},
        content=bytes(160 * 120),
        headers=OCTET,
    )
    assert r.status_code == 200, r.text
    return r.json()["frame_id"]


def ask(client, **body):
    return client.post("/api/v1/ask", json=body)


def test_ask_without_capture(client):
    r = ask(client, task="read")
    assert r.status_code == 409 and r.json()["error"]["code"] == "no_capture"


def test_read_returns_ocr_text(client, stub_ocr, fake_ai):
    fid = capture(client, stub_ocr)
    j = ask(client, task="read", frame_id=fid).json()
    assert j["source"] == "ocr" and j["answer"] == j["ocr_text"] == "TOTAL 132.50 EGP"
    assert fake_ai.calls == []


def test_explain_then_follow_up_keeps_history(client, stub_ocr, fake_ai):
    fid = capture(client, stub_ocr)
    j = ask(client, task="explain", frame_id=fid).json()
    assert j["source"] == "ai" and j["model"] == "fake-model"
    assert j["ocr_text"] == "TOTAL 132.50 EGP"  # OCR kept separate from interpretation
    ask(client, task="ask", question="how much in total?")
    assert "fake answer" in fake_ai.calls[1][1]  # previous answer is in the follow-up prompt


def test_new_capture_replaces_context(client, stub_ocr):
    old = capture(client, stub_ocr)
    capture(client, stub_ocr, text="EXIT")
    r = ask(client, task="read", frame_id=old)
    assert r.status_code == 409 and r.json()["error"]["code"] == "capture_expired"
    assert ask(client, task="read").json()["answer"] == "EXIT"


def test_low_quality_capture_asks_for_recapture(client, stub_ocr, fake_ai):
    capture(client, stub_ocr, status=OcrStatus.low_quality, text="blur")
    j = ask(client, task="explain", answer_lang="ar").json()
    assert j["needs_recapture"] and j["source"] == "system" and j["answer_lang"] == "ar"
    assert fake_ai.calls == []


def test_ask_requires_question(client, stub_ocr):
    capture(client, stub_ocr)
    r = ask(client, task="ask", question="   ")
    assert r.status_code == 422 and r.json()["error"]["code"] == "missing_question"


def test_bad_task_and_long_question(client, stub_ocr):
    capture(client, stub_ocr)
    assert ask(client, task="dance").status_code == 422
    assert ask(client, task="ask", question="x" * 501).status_code == 422


def test_ai_down_is_502(client, stub_ocr, fake_ai):
    capture(client, stub_ocr)
    fake_ai.error = AiUnavailable("all models failed")
    r = ask(client, task="explain")
    assert r.status_code == 502 and r.json()["error"]["code"] == "ai_unavailable"


def test_ai_not_configured_is_503(client, stub_ocr):
    from app.api.v1 import get_ai_provider
    from app.main import app

    capture(client, stub_ocr)
    app.dependency_overrides[get_ai_provider] = lambda: None
    r = ask(client, task="explain")
    assert r.status_code == 503 and r.json()["error"]["code"] == "ai_not_configured"
    assert ask(client, task="read").status_code == 200  # read still works without AI


def test_ai_quota_is_429(client, stub_ocr, fake_ai):
    capture(client, stub_ocr)
    fake_ai.error = AiQuotaExceeded("all models failed: m: 429")
    r = ask(client, task="explain")
    assert r.status_code == 429 and r.json()["error"]["code"] == "ai_quota_exceeded"
