"""AI service + conversation logic with a TEST-ONLY fake provider (no network)."""

import pytest

from app.services.ai_service import (
    SYSTEM_PROMPT,
    AiUnavailable,
    ModelReply,
    Task,
    Verdict,
    answer,
    build_prompt,
    unverified_numbers,
)
from app.services.conversation_service import CaptureContext, ConversationStore
from app.tests.conftest import FakeProvider


def ctx(status="ok", text="TOTAL 132.50 EGP", lang="en", turns=None):
    return CaptureContext("f1", lang, status, text, 0.0, turns or [])


@pytest.mark.parametrize("status", ["no_text", "low_quality"])
@pytest.mark.parametrize("lang", ["en", "ar"])
def test_unusable_capture_never_calls_model(status, lang):
    ai = FakeProvider()
    r = answer(ctx(status=status, text=""), Task.explain, None, lang, ai)
    assert r.needs_recapture and not r.answered and r.source == "system" and r.answer
    assert ai.calls == []


def test_read_skips_model():
    ai = FakeProvider()
    r = answer(ctx(), Task.read, None, "en", ai)
    assert (r.answer, r.source, r.model) == ("TOTAL 132.50 EGP", "ocr", None)
    assert ai.calls == []


def test_read_works_without_provider():
    assert answer(ctx(), Task.read, None, "en", None).source == "ocr"


def test_ai_task_without_provider_raises():
    with pytest.raises(AiUnavailable):
        answer(ctx(), Task.explain, None, "en", None)


def test_explain_uses_model_and_reports_source():
    ai = FakeProvider(ModelReply("You paid 132.50 EGP in total.", Verdict.answered, True, "m1"))
    r = answer(ctx(), Task.explain, None, "en", ai)
    assert (r.source, r.model, r.sensitive, r.unverified_numbers) == ("ai", "m1", True, [])
    system, prompt = ai.calls[0]
    assert system == SYSTEM_PROMPT
    assert "TOTAL 132.50 EGP" in prompt and "English" in prompt


def test_not_in_text_is_not_a_recapture():
    ai = FakeProvider(ModelReply("The text doesn't say.", Verdict.not_in_text, False, "m1"))
    r = answer(ctx(), Task.ask, "what is the date?", "en", ai)
    assert (r.answered, r.needs_recapture) == (False, False)


def test_text_unclear_means_recapture():
    ai = FakeProvider(ModelReply("Part is cut off.", Verdict.text_unclear, False, "m1"))
    r = answer(ctx(), Task.explain, None, "en", ai)
    assert (r.answered, r.needs_recapture) == (False, True)


def test_translate_goes_to_other_language():
    ai = FakeProvider()
    r = answer(ctx(lang="ar", text="مخرج الطوارئ"), Task.translate, None, "ar", ai)
    assert r.answer_lang == "en"
    assert "into English" in ai.calls[0][1]


def test_question_and_history_in_prompt():
    c = ctx(turns=[("explain", "It is a receipt.")])
    p = build_prompt(c, Task.ask, "how much was milk?", "en")
    assert "how much was milk?" in p and "It is a receipt." in p


def test_unverified_numbers():
    src = "Milk 32.50 ٢٥٠ مل"
    assert unverified_numbers("Milk was 32.50", src) == []
    assert unverified_numbers("250 ml", src) == []  # Arabic-Indic digits match ASCII
    assert unverified_numbers("Milk was 35.50", src) == ["35"]


def test_store_replace_expire_and_turn_limit():
    now = [0.0]
    s = ConversationStore(ttl_s=10, max_turns=2, clock=lambda: now[0])
    s.set_capture("a", "en", "ok", "x")
    for i in range(3):
        s.add_turn("a", f"q{i}", f"a{i}")
    assert [q for q, _ in s.get().turns] == ["q1", "q2"]
    s.add_turn("old", "q", "a")  # turn for a replaced capture is ignored
    assert len(s.get().turns) == 2
    s.set_capture("b", "en", "ok", "y")
    assert s.get().frame_id == "b" and s.get().turns == []
    now[0] = 11
    assert s.get() is None
