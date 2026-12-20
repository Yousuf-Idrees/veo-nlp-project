"""Whole-system check through the running backend. Run from backend/:
     python ../test/full_test.py
Pictures are the project's SIMULATED fixtures, shrunk to camera quality (320x240 gray)."""
import json, sys, time, urllib.error, urllib.request
from pathlib import Path
import cv2, numpy as np
B = "http://127.0.0.1:8000"; FX = Path(__file__).parent.parent / "backend/app/tests/fixtures"; res = []

def post(path, data, kind="application/json"):
    d = data if isinstance(data, bytes) else json.dumps(data).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(B + path, d, {"Content-Type": kind}), timeout=120))

def show(gray):
    h, w = gray.shape; s = min(320 / w, 240 / h); a = cv2.resize(gray, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    c = np.full((240, 320), 60, np.uint8); y, x = (240 - a.shape[0]) // 2, (320 - a.shape[1]) // 2; c[y:y + a.shape[0], x:x + a.shape[1]] = a
    return post("/api/v1/frames?width=320&height=240&format=gray8&lang=auto", c.tobytes(), "application/octet-stream")

def card(*lines):
    c = np.full((240, 320), 245, np.uint8)
    for i, t in enumerate(lines): cv2.putText(c, t, (18, 75 + 60 * i), cv2.FONT_HERSHEY_SIMPLEX, 1.1, 10, 3, cv2.LINE_AA)
    return cv2.GaussianBlur(c, (0, 0), .8)

def check(name, fn):
    t = time.time()
    try: ok, info = fn()
    except urllib.error.HTTPError as e: ok, info = False, f"{e.code} {e.read()[:140].decode()}"
    except Exception as e: ok, info = False, repr(e)
    res.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {name:44} {time.time()-t:4.1f}s  {str(info)[:150]}", flush=True)

def fx(n): return cv2.imread(str(FX / f"{n}.jpg"), 0)
def ocr(g, *want):
    f = show(g); t = f["ocr"]["text"]; return all(w.lower() in t.lower() for w in want), f"[{f['ocr']['lang']}] " + (t or f["ocr"]["status"]).replace("\n", " / ")
def say(text, test):
    c = post("/api/v1/command", {"text": text}); a = c.get("answer") or {}
    return test(c, a), f"{c['intent']} {c['confidence']:.2f} {a.get('source') or c['action']}: {(a.get('answer') or c.get('message') or '')}".replace("\n", " / ")

check("Backend running", lambda: (json.load(urllib.request.urlopen(B + "/api/v1/health"))["status"] == "ok", "ok"))
check("Read English", lambda: ocr(card("THE SHOP", "IS OPEN"), "shop", "open"))
check("Translate EN->Egyptian, YOUR model", lambda: say("ترجمها", lambda c, a: a.get("source") == "mt" and a["answer_lang"] == "ar"))
def sound():
    u = post("/api/v1/command", {"text": "repeat"})["audio_url"]; w = urllib.request.urlopen(B + u).read(); return len(w) > 8000, f"{(len(w)-44)/32000:.1f}s of Arabic speech"
check("Speak it (Arabic) + repeat", sound)
check("Explain (English)", lambda: say("explain it", lambda c, a: a.get("source") == "ai"))
check("Summarize", lambda: say("summarize it", lambda c, a: a.get("source") == "ai"))
check("Read price card", lambda: ocr(card("COFFEE", "PRICE 50 EGP"), "50"))
check("Question: how much is it", lambda: say("how much is it", lambda c, a: "50" in a.get("answer", "")))
check("Safety: medicine not sent to your model", lambda: (show(card("Take 1 tablet", "twice daily")) and say("translate it", lambda c, a: a.get("source") == "ai")))
check("Read receipt", lambda: ocr(fx("en_receipt_01"), "total"))
check("Receipt question (exact calculation)", lambda: say("what is the total", lambda c, a: a.get("answered")))
check("Read Arabic sign", lambda: ocr(fx("ar_sign_01"), "مخرج"))
check("Explain in Egyptian command", lambda: say("اشرحلي", lambda c, a: a.get("source") == "ai" and a["answer_lang"] == "ar"))
check("Translate AR->English (Gemini)", lambda: say("translate it", lambda c, a: a.get("answer_lang") == "en"))
check("Read Arabic menu with prices", lambda: ocr(fx("ar_menu_01"), "١٥"))
check("Arabic price question", lambda: say("الفول بكام", lambda c, a: "15" in a.get("answer", "").translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))))
check("Stop", lambda: say("اسكت", lambda c, a: c["action"] == "stop"))
check("Out of scope refused", lambda: say("what is the weather tomorrow", lambda c, a: c["action"] in ("out_of_scope", "clarify")))
check("No text -> says so", lambda: (show(fx("none_notext_01"))["ocr"]["status"] != "ok", "no text invented"))
blank = np.full((240, 320), 128, np.uint8); show(blank)   # leave no test picture behind as 'last picture'
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(sum(res) != len(res))
