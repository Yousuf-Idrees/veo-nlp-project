---
name: doc-writer
description: Use when creating or updating VEO documentation: README, hardware, wiring, api, audio, testing, architecture docs.
---

# Doc Writer

## Files
`README.md`, `docs/{architecture,hardware,wiring,api,audio,testing}.md`

## Rules
- Mark each capability **Verified** (with how/when) or **Unverified**. Never document the unverified as confirmed.
- README: purpose, architecture, hardware, setup (firmware, backend, frontend), env vars, run, test, limitations, troubleshooting, done/not done.
- `hardware.md`: exact board, camera pinout, voltages, regulator, protection, charging.
- `audio.md`: phone model, OS, browser, mic routing result, STT/TTS behavior, limits.
- `api.md`: request/response formats, error codes, timeouts.
- `testing.md`: real test cases, results, OCR limits of the OV7670.
- Exact commands in code blocks. Short, scannable, no fluff.
- Update docs in the same change as the code or hardware decision.
