---
name: fastapi-backend
description: Use for VEO backend work: FastAPI routes, image upload validation, Pydantic schemas, config, logging, and pytest.
---

# FastAPI Backend

## Layout
`backend/app/{main.py, api/, services/, schemas/, core/, tests/}`
Services: `image_processing.py`, `ocr_service.py`, `ai_service.py`, `conversation_service.py`.

## Rules
- Prefix `/api/v1`. Keep endpoints minimal: health, device status, upload/capture, ask, repeat.
- Image upload: binary/multipart + metadata (width, height, pixel format). Validate size, dimensions, format. Reject malformed payloads. Return a request id.
- Raw frames are not JPEG/PNG. Decode by declared format (RGB565/YUV) with OpenCV/NumPy.
- Pydantic models for every request/response. Structured errors with codes.
- Config via env vars (`pydantic-settings`), `.env.example` committed, `.env` ignored.
- Images held in memory only. No disk storage by default. Do not log image bytes, OCR text, or conversations.
- Conversation context: in-memory, last capture only, expires.
- No DB, no queues, no agent framework.

## Commands
`uvicorn app.main:app --reload` · `pytest -q`

## Tests
Use real sample frames from the camera in `backend/app/tests/fixtures/` (gitignored if private). Test: bad size, bad format, oversize, valid decode.
