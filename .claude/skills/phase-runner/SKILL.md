---
name: phase-runner
description: Use at the start of any VEO task to identify the current phase, work only on it, and verify its completion criterion before moving on.
---

# Phase Runner

## Phases and completion criteria
1. Hardware feasibility → documented, electrically safe design + confirmed capture method.
2. Camera capture → valid OV7670 image received on a computer.
3. Wi-Fi transmission → real frame reaches backend and decodes.
4. OCR → text extracted from a documented set of real captures.
5. AI → useful answer about a real capture.
6. Companion app → full image-to-answer flow from the UI.
7. Earbud interaction → spoken command in, answer heard in earbuds.
8. Battery operation → stable run on battery, no resets.
9. Wearable prototype → worn, captures, results in earbuds.

## Procedure
1. State the current phase (check `docs/` and git log). Do not skip ahead.
2. Plan the smallest change that moves toward the criterion.
3. Implement, run tests, and state what was verified vs what needs physical hardware.
4. Update docs.
5. Report: done / not done / blocked, plus the next smallest step.

Never mark a phase complete without evidence (test output, captured image, measurement).
