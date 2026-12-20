"""OCR accuracy on fixtures (SIMULATED unless fixtures are real OV7670 captures).

Usage (from backend/):  python -m scripts.eval_ocr [--variants default|sweep] [--json out.json]

CER = edit distance / reference length, whitespace collapsed, line breaks ignored.
Text is compared exactly: no case folding, no digit normalization.
"""

import argparse
import json
import time
from pathlib import Path

import cv2

from app.schemas.frame import PixelFormat
from app.services.image_processing import decode_frame, encode_rgb565
from app.services.ocr_service import OcrConfig, OcrLang, OcrService

FIXTURES = Path(__file__).resolve().parents[1] / "app" / "tests" / "fixtures"

CONDITIONS = {
    "full_1280x960": None,
    "qvga_gray_320x240": (320, 240, True),
    "qqvga_rgb565_160x120": (160, 120, False),
}

SWEEP = {
    f"up{u}{'_clahe' if c else ''}": OcrConfig(upscale=u, clahe=c, low_quality_conf=0.0)
    for u in (1, 2, 4)
    for c in (False, True)
}


def norm(s: str) -> str:
    return " ".join(s.split())


def cer(ref: str, hyp: str) -> float:
    ref, hyp = norm(ref), norm(hyp)
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = list(range(len(hyp) + 1))
    for i, rc in enumerate(ref, 1):
        cur = [i]
        for j, hc in enumerate(hyp, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rc != hc)))
        prev = cur
    return prev[-1] / len(ref)


def make_frame(path: Path, cond):
    img = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if cond is None:
        return img
    w, h, gray = cond
    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    if gray:
        return decode_frame(
            cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).tobytes(), w, h, PixelFormat.gray8
        )
    return decode_frame(encode_rgb565(img), w, h, PixelFormat.rgb565_be)


def lang_of(stem: str) -> OcrLang:
    return OcrLang.ar if stem.startswith("ar_") else OcrLang.en


def summarize(rows: list[dict]) -> None:
    """Per condition/variant: status counts and CER of results marked ok (what the user hears)."""
    print("\ncondition              variant    ok  low  none  meanCER(all)  meanCER(ok)  maxCER(ok)")
    keys = sorted({(r["condition"], r["variant"]) for r in rows})
    for c, v in keys:
        rs = [r for r in rows if (r["condition"], r["variant"]) == (c, v)]
        ok = [r["cer"] for r in rs if r["status"] == "ok"]
        n = {s: sum(r["status"] == s for r in rs) for s in ("ok", "low_quality", "no_text")}
        allc = sum(r["cer"] for r in rs) / len(rs)
        okm = f"{sum(ok) / len(ok):.3f}" if ok else "-"
        okx = f"{max(ok):.3f}" if ok else "-"
        print(
            f"{c:22} {v:10} {n['ok']:2}  {n['low_quality']:3}  {n['no_text']:4}  "
            f"{allc:12.3f}  {okm:>11}  {okx:>10}"
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", choices=["default", "sweep"], default="default")
    ap.add_argument("--json")
    args = ap.parse_args()

    svc = OcrService()
    variants = SWEEP if args.variants == "sweep" else {"default": svc.cfg}
    rows = []
    for path in sorted(FIXTURES.glob("*.jpg")):
        ref = (path.with_suffix(".txt")).read_text(encoding="utf-8")
        lang = lang_of(path.stem)
        for cname, cond in CONDITIONS.items():
            frame = make_frame(path, cond)
            for vname, cfg in variants.items():
                if cond is None and vname not in ("default", "up1"):
                    continue  # full-res is only the reference
                t = time.time()
                r = svc.read(frame, lang, cfg)
                raw = "\n".join(ln.text for ln in r.lines)
                rows.append(
                    dict(
                        image=path.stem,
                        condition=cname,
                        variant=vname,
                        status=r.status.value,
                        mean_conf=r.mean_confidence,
                        cer=round(cer(ref, raw), 3),
                        seconds=round(time.time() - t, 2),
                        hyp=norm(raw),
                    )
                )
                x = rows[-1]
                print(
                    f"{x['image']:16} {cname:22} {vname:10} {x['status']:11} "
                    f"conf={x['mean_conf']:.3f} CER={x['cer']:.3f} {x['seconds']}s",
                    flush=True,
                )
    summarize(rows)
    if args.json:
        Path(args.json).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
