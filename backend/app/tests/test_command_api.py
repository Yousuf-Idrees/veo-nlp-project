"""/api/v1/command: real language ID + real intent model; OCR stubbed, AI faked (TEST-ONLY)."""

import pytest

from app.nlp import intent
from app.services.ocr_service import OcrLine, OcrResult, OcrStatus


def capture(client, stub_ocr, text="Milk 1L 32.50"):
    stub_ocr.next = OcrResult(OcrStatus.ok, text, [OcrLine(text, 0.99, [0, 0, 10, 20])])
    r = client.post("/api/v1/frames", params={"width": 160, "height": 120, "format": "gray8"},
                    content=bytes(160 * 120), headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 200


def cmd(client, text, **kw):
    r = client.post("/api/v1/command", json={"text": text, **kw})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("text", ["read this", "اقرأ ده", "e2ra da"])
def test_read_this_means_new_capture(client, text):
    assert cmd(client, text)["action"] == "capture"


@pytest.mark.parametrize("text", ["stop", "كفاية", "khalas"])
def test_stop(client, text):
    assert cmd(client, text)["action"] == "stop"


def test_follow_up_without_capture_asks_for_one(client):
    j = cmd(client, "how much is the milk")
    assert j["action"] == "need_capture" and j["message"]
    assert client.get(j["audio_url"]).status_code in (200, 503)  # 503 only if voices missing


def test_question_is_answered_about_last_capture(client, stub_ocr, fake_ai):
    capture(client, stub_ocr)
    j = cmd(client, "how much is the milk")
    assert (j["intent"], j["action"], j["answer_lang"]) == ("question", "answer", "en")
    assert j["answer"]["task"] == "ask"
    assert "how much is the milk" in fake_ai.calls[-1][1]  # the utterance is the question


def test_arabizi_is_answered_in_arabic(client, stub_ocr, fake_ai):
    capture(client, stub_ocr)
    j = cmd(client, "el laban b kam")
    assert (j["text_lang"], j["arabizi"], j["answer_lang"], j["action"]) == ("ar", True, "ar", "answer")
    assert "Arabic" in fake_ai.calls[-1][1]


def test_read_again_uses_last_capture_without_ai(client, stub_ocr, fake_ai):
    capture(client, stub_ocr)
    j = cmd(client, "read it again")
    assert j["intent"] == "read" and j["answer"]["source"] == "ocr"
    assert fake_ai.calls == []


def test_repeat_replays_last_answer(client, stub_ocr):
    capture(client, stub_ocr)
    first = cmd(client, "read it again")
    j = cmd(client, "say that again")
    assert j["action"] == "repeat" and j["audio_url"] == first["audio_url"]


def test_repeat_with_nothing_said_yet(client):
    j = cmd(client, "say that again")
    assert j["action"] == "clarify" and j["message"]


def test_low_confidence_asks_instead_of_guessing(client, monkeypatch):
    monkeypatch.setattr(intent, "CONFIDENCE_MIN", 0.99)
    j = cmd(client, "how much is the milk")
    assert j["intent"] == "unclear" and j["action"] == "clarify"


def test_explicit_answer_language_wins(client, stub_ocr):
    capture(client, stub_ocr)
    assert cmd(client, "el laban b kam", answer_lang="en")["answer_lang"] == "en"


def test_empty_text(client):
    assert client.post("/api/v1/command", json={"text": "  "}).status_code == 422


def test_frames_response_has_nlp(client, stub_ocr):
    stub_ocr.next = OcrResult(OcrStatus.ok, "SUPER SAVE\nBread 15.00\nTOTAL 32.50 EGP",
                              [OcrLine("SUPER SAVE", 0.99, [0, 0, 10, 20])])
    r = client.post("/api/v1/frames", params={"width": 160, "height": 120, "format": "gray8"},
                    content=bytes(160 * 120), headers={"Content-Type": "application/octet-stream"})
    nlp = r.json()["nlp"]
    assert nlp["doc_type"]["label"] == "receipt"
    assert [(e["type"], e["text"]) for e in nlp["entities"]] == [("PRICE", "15.00"), ("TOTAL", "32.50 EGP")]


def test_medicine_is_sensitive_even_if_llm_says_no(client, stub_ocr, fake_ai):
    capture(client, stub_ocr, "Paracetamol 500 mg\nTake 1 tablet every 6 hours")
    j = cmd(client, "explain it")  # fake AI reply has sensitive=False
    assert j["answer"]["doc_type"] == "medicine" and j["answer"]["sensitive"] is True


def test_ai_answer_gets_hallucination_check(client, stub_ocr, fake_ai):
    from app.services.ai_service import ModelReply, Verdict

    capture(client, stub_ocr, "Milk 1L 32.50")
    fake_ai.reply = ModelReply("The milk was 35.50.", Verdict.answered, False, "fake")
    f = cmd(client, "how much is the milk")["answer"]["faithfulness"]
    assert f["supported"] is False and f["unsupported_sentences"] == ["The milk was 35.50."]


def test_out_of_scope_gets_spoken_reply(client):
    j = cmd(client, "set an alarm for seven am")
    assert j["action"] == "out_of_scope" and j["message"] and j["audio_url"]


def test_receipt_question_answered_exactly_without_ai(client, stub_ocr, fake_ai):
    capture(client, stub_ocr, "CITY MARKET\nBread 15.00\nMilk 1L 32.50\nTOTAL 47.50 EGP")
    j = cmd(client, "what's the cheapest item?")
    assert j["answer"]["source"] == "table" and "Bread" in j["answer"]["answer"]
    assert fake_ai.calls == []  # no LLM needed


def test_question_answered_offline_when_ai_quota_is_out(client, stub_ocr, fake_ai):
    from app.services.ai_service import AiQuotaExceeded

    capture(client, stub_ocr, "ORANGE JUICE\nVolume: 1 L\nExpiry: 20/01/2027")
    fake_ai.error = AiQuotaExceeded("all models failed: 429")
    j = cmd(client, "when does it expire?")
    assert j["answer"]["source"] == "extractive" and j["answer"]["answer"] == "20/01/2027"


def test_offline_says_not_in_text(client, stub_ocr, fake_ai):
    from app.services.ai_service import AiUnavailable

    capture(client, stub_ocr, "EMERGENCY EXIT\nKeep this door clear")
    fake_ai.error = AiUnavailable("down")
    a = cmd(client, "how much is a ticket?")["answer"]
    assert a["source"] == "extractive" and a["answered"] is False
