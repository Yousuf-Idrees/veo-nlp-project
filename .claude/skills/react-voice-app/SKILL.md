---
name: react-voice-app
description: Use for the VEO React + TypeScript companion app: status UI, capture flow, speech recognition, text-to-speech, Arabic RTL, earbud audio testing.
---

# React Voice App

## Stack
React + TypeScript (Vite), responsive CSS, fetch. Layout: `frontend/src/{components,pages,services,hooks,types,i18n}`.

## UI must have
Title, ESP32 status, backend status, capture button, loading states, OCR text, AI answer, question input, mic button, TTS controls (play, stop, repeat), EN/AR switch, errors with retry, new capture.

## Rules
- Never show success before the operation succeeded. Show real status and clear errors.
- Text input always works; mic is an enhancement.
- Speech recognition: `SpeechRecognition`/`webkitSpeechRecognition` where supported. Do not promise background or continuous recognition. Test on the real phone + earbuds and record results in `docs/audio.md`.
- TTS: `speechSynthesis`; check Arabic voice availability; allow stop/interrupt and repeat last answer.
- Arabic: `dir="rtl"`, i18n strings for both languages.
- No API keys in the frontend. All AI calls go through the backend.
- If the browser cannot do hands-free reliably, document it and propose a native wrapper. Do not fake it.

## Commands
`npm install` · `npm run dev` · `npm run build` · `npm test`
