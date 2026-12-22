# ADR-0039: Live ASR Split (Gateway + `voice` Service) and Backpressure

## Status
Accepted

## Context
MeetMind keeps the FastAPI API image lean with zero ML dependencies. Live streaming requires Silero VAD and `faster-whisper` (`base`, int8 CPU) across up to 10 concurrent sessions with caption latency p95 <= 4 s.

## Options Considered
1. **Run `faster-whisper` inside FastAPI API workers**
   - Pros: Zero HTTP hop.
   - Cons: Violates lean API constraint, blocks event loop, bloats image, breaks horizontal scaling.
2. **Dedicated new live-ASR microservice**
   - Pros: Isolated scaling.
   - Cons: Duplicates model loading and `X-Internal-Token` plumbing already present in `voice/`.
3. **Extend existing `voice/` service with `POST /live/transcribe-window`**
   - Pros: Reuses existing internal service, `ml` Compose profile, auth token, and model cache; API gateway owns protocol, state, quotas, consent, and bounded per-session queues.
   - Cons: Small internal HTTP overhead per transcription window.

## Decision
Add `POST /live/transcribe-window` to `voice/app.py` behind `X-Internal-Token`, and put a `LiveTranscriber` Protocol in `backend/app/live/` with `HttpLiveTranscriber` and `FakeLiveTranscriber` (tests/CI). Each session uses a bounded queue; when queue pressure exceeds threshold, the gateway widens the window up to `LIVE_MAX_WINDOW_SECONDS` and emits `{type:"degraded"}`.

## Why
Preserves the lean API image, minimizes moving parts, and degrades gracefully under CPU load instead of OOMing or stalling clients.

## Consequences
- Default Compose/CI run with `LIVE_TRANSCRIBER_BACKEND=fake`; `ml` profile runs `voice` with `WHISPER_LIVE_MODEL=base`.
- Backpressure is observable via both WS `degraded` messages and Prometheus metrics (M4).

## Revisit When
Single-host CPU saturates below target concurrency, motivating gRPC streaming or GPU-backed ASR workers.
