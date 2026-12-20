"""Same Arabic tasks to Gemini and to Claude, side by side (uses real API quota, ~8 calls each).
Run:  cd backend && PYTHONPATH=. .venv/bin/python ../test/compare_arabic.py
"""
import time

from app.core.config import get_settings
from app.services import ai_service as A
from app.services.anthropic_provider import AnthropicProvider
from app.services.conversation_service import CaptureContext
from app.services.gemini_provider import GeminiProvider

s = get_settings()
providers = {}
if s.ai_api_key and s.ai_api_key.get_secret_value():
    providers["Gemini"] = GeminiProvider(s.ai_api_key.get_secret_value(), ["gemini-3.5-flash"], 40)
if s.anthropic_api_key and s.anthropic_api_key.get_secret_value():
    providers["Claude"] = AnthropicProvider(
        s.anthropic_api_key.get_secret_value(), s.anthropic_model, 40, s.anthropic_effort)
if "Claude" not in providers:
    print("ANTHROPIC_API_KEY is not set in backend/.env, so only Gemini will run.")

CASES = [
    (CaptureContext("f", "ar", "ok", "مخرج الطوارئ\nممنوع استخدام المصعد عند الحريق", 0, doc_type="sign"),
     A.Task.explain, None, "ar"),
    (CaptureContext("f", "en", "ok", "DO NOT TOUCH THE DOOR\nWET PAINT", 0, doc_type="sign"),
     A.Task.translate, None, "ar"),
    (CaptureContext("f", "en", "ok", "Menu\nCoffee 50 pounds\ncake 70 pounds\nwater 30 pounds", 0, doc_type="menu"),
     A.Task.ask, "ايه ارخص حاجة؟", "ar"),
    (CaptureContext("f", "ar", "ok", "يُحفظ في مكان بارد وجاف\nبعيدًا عن متناول الأطفال", 0, doc_type="product_label"),
     A.Task.ask, "يعني ايه الكلام ده؟", "ar"),
    (CaptureContext("f", "ar", "ok", "ممنوع الوقوف أمام الباب", 0, doc_type="sign"),
     A.Task.translate, None, "en"),
]

for name, p in providers.items():
    print(f"\n===== {name} =====")
    for ctx, task, q, lang in CASES:
        t = time.time()
        try:
            r = p.generate(A.SYSTEM_PROMPT, A.build_prompt(ctx, task, q, lang))
            out = f"{r.answer}   [{r.model}]"
        except Exception as e:  # show the failure, keep going
            out = f"ERROR {type(e).__name__}: {e}"
        print(f"[{time.time() - t:4.1f}s] {task.value:9s} {out}")
