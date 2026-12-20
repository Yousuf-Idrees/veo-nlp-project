---
name: ocr-pipeline
description: Use for VEO OCR work: OpenCV preprocessing, PaddleOCR English/Arabic, confidence handling, and measuring accuracy on real camera images.
---

# OCR Pipeline

## Flow
validate → decode → preprocess (only what measurably helps) → PaddleOCR → order text → confidence → result.

## Rules
- Verify PaddleOCR English and Arabic models actually load before promising Arabic.
- Candidate preprocessing: grayscale, CLAHE contrast, denoise, upscale (important for low-res OV7670), threshold. Keep a change only if the score improves on the test set.
- Return: `text`, `lines[{text, confidence, box}]`, `status` in {`ok`, `no_text`, `low_quality`}.
- Distinguish no text from too blurry/small. On low quality, tell the user to recapture.
- Never invent or "fix" words or numbers.
- Keep OCR behind `ocr_service.py` so the engine can be swapped.

## Evaluation
Keep a small labeled set of real captures (distance, lighting, angle, font size, EN/AR). Script computes character error rate per condition. Document what the OV7670 can and cannot read in `docs/testing.md`.
