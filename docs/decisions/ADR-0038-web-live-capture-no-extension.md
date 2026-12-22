# ADR-0038: Browser-Only Live Capture via `getDisplayMedia` + `AudioWorklet`

## Status
Accepted

## Context
Phase 4 delivers live meeting capture without any browser extension. Users join meetings in Chrome/Edge and need both their own microphone and the meeting tab's audio streamed as 16 kHz mono PCM16 with speaker distinction.

## Options Considered
1. **Browser extension (tabCapture API)**
   - Pros: Captures background tabs without picker prompt.
   - Cons: Explicitly excluded from project scope; requires extension packaging, store review, and separate auth flow.
2. **Desktop system audio capture agent (Electron/native)**
   - Pros: Captures Zoom/Teams desktop apps.
   - Cons: High maintenance and OS permission complexity; out of scope.
3. **Web app `/live` using `getDisplayMedia` + `getUserMedia` + `AudioWorklet`**
   - Pros: Zero install; reuses BFF auth and `RecordingConsentNotice`; two tagged channels (`mic` = `"You"`, `tab` = `"Others"`) provide honest live attribution without weak live diarization.
   - Cons: Chrome/Edge-oriented for tab audio; cannot capture native Zoom/Teams desktop apps.

## Decision
Build `/live` in Next.js with a framework-free `web/src/lib/live-client` protocol client and an `AudioWorklet` 16 kHz PCM16 resampler sending separate `mic` and `tab` channel frames over WebSocket.

## Why
Meets the zero-extension constraint, keeps the WebSocket protocol testable outside React, and states speaker limits honestly in the UI.

## Consequences
- UI explicitly states live labels are `"You"` and `"Others"`; real diarization runs post-meeting via pyannote in Phase 2.
- Playwright e2e stubs `getDisplayMedia` and uses Chromium fake mic flags (documented in `docs/WEB.md`).

## Revisit When
Desktop Zoom/Teams capture becomes a requirement (would justify an optional native companion or browser extension client reusing the same WS protocol).
