"""VEO's own translator: routing and safety rules (the model itself is stubbed)."""

import pytest

from app.services import ai_service
from app.services.ai_service import Task
from app.services.conversation_service import ConversationStore
from app.services.mt_service import Translator, prepare


class Fixed(Translator):
    def __init__(self, out):
        self.out = out

    def raw(self, lines):
        return self.out[: len(lines)]


def ctx(text, doc="sign", lang="en"):
    s = ConversationStore(ttl_s=60, max_turns=3)
    s.set_capture("f", lang, "ok", text, doc)
    return s.get()


def test_caps_are_normalised():
    assert prepare("SHAKE WELL") == "Shake well"
    assert prepare("Call Ali") == "Call Ali"


@pytest.mark.parametrize("src,out,ok", [
    ("EXIT", "الخروج", True),
    ("PRICE 50", "السعر ٥٠", True),  # same number, other digits
    ("PRICE 50", "السعر 15", False),
    ("EXIT", "exit", False),
    ("Take one tablet", "خد لوح", False),
    ("OPEN 9 AM", "افتح 9", False),
])
def test_safety_rules(src, out, ok):
    assert (Fixed([out]).translate(src) is not None) is ok


def test_own_model_translates_without_calling_ai():
    r = ai_service.answer(ctx("EXIT"), Task.translate, None, "en", None, translator=Fixed(["الخروج"]))
    assert (r.answer, r.answer_lang, r.source) == ("الخروج", "ar", "mt")


@pytest.mark.parametrize("c", [ctx("EXIT", doc="medicine"), ctx("خروج", lang="ar")])
def test_medicine_and_arabic_source_do_not_use_it(c):
    with pytest.raises(ai_service.AiUnavailable):  # no AI configured here -> proves it was skipped
        ai_service.answer(c, Task.translate, None, "en", None, translator=Fixed(["x"]))
