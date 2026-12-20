---
name: ai-service
description: Use for VEO AI interpretation: explain, summarize, translate, Q&A on captured text/images, provider interface, prompts, and uncertainty handling.
---

# AI Service

## Design
- `ai_service.py` exposes one provider-agnostic interface (e.g. `answer(task, ocr_text, image=None, language)`). Provider code lives in one adapter file.
- Keys from env vars only, backend only.
- Skip the model when OCR plus simple logic suffices (plain "read this").
- Use a vision model only when OCR cannot answer and the image is available.

## Prompt rules
- Answer only from provided OCR text or image. Never invent information.
- Preserve numbers, dates, names, amounts exactly.
- Say when text is unclear; ask for a clearer capture.
- Keep "text read from image" separate from "AI interpretation" in the response schema.
- Medical, legal, financial: state uncertainty, not authoritative.
- Spoken answers short (2-3 sentences) unless a full read-out is requested.
- Reply in the user's chosen language (English or Arabic).

## Intent routing
New capture needed ("read this") vs follow-up on last capture ("what does paragraph 2 mean"). If unclear, return a short clarification question.

## Tell the user
When an external AI service receives image or text, surface that in the UI/docs.
