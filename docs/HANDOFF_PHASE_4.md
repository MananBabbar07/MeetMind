# Handover: Phase 4 Complete (Final State)

All four phases of **MeetMind** are complete on branch `phase-4-live-deploy` (`main` untouched, nothing pushed).

## Final Architecture

- **Core:** FastAPI, PostgreSQL 16 + `pgvector` (migrations `0001`–`0004`), Redis 7, MinIO S3, Celery (`default` + `ml` profile), standalone `voice/` microservice (`faster-whisper` + `Piper`), Next.js `15.5.31` App Router web app with BFF auth & OpenAPI typegen.
- **Phase 4 Additions:**
  - **M0:** Upgraded `next` & `eslint-config-next` to `15.5.31` (CVE-2025-66478); AES-256-GCM envelope encryption for `pii_mappings` (`KeyProvider` Protocol, `EnvKeyProvider`); `EmailSender` Protocol (`SMTP`, `Console`, `Fake`) + raw `invite_token` suppressed outside `test`; `consent_records` table enforced before upload & live start.
  - **M1–M2:** `WS /api/v1/live/ws` (first-message auth, in-band refresh, monotonic `seq`, Redis resumable state TTL `600s`, bounded queue with `degraded` backpressure, concurrency & quota limits, chunked PCM persistence); `POST /live/transcribe-window` in `voice/app.py` + `FakeLiveTranscriber`; `StablePrefixFinalizer`; `live_draft` transcript superseded by batch; advisory-only `item_candidate` reusing existing batch guardrails/agents/judge; text-only live Q&A; stop-to-batch WAV handoff.
  - **M3:** `/live` page + framework-free `web/src/lib/live-client` + `public/pcm-worklet.js` + Vitest + Playwright `live.spec.ts` (with `getDisplayMedia` stub).
  - **M4:** Optional OTel SDK (`OTEL_ENABLED`), `infra/otel/collector-config.yaml`, `GET /metrics` Prometheus exposition, request-ID/trace-ID correlation in `structlog`.
  - **M5:** `evals/live_eval.py` integrated into `evals/runner.py` and `evals/thresholds.json`.
  - **M6:** `loadtest/live_k6.js` + measured 10-session concurrent live WS benchmark in `docs/LOAD_TEST.md`.
  - **M7:** Redis Lua rate limiter (`app/security/rate_limit.py`), security headers + CSP (`middleware.py`, `web/next.config.mjs`, `Caddyfile`), CI security scan jobs.
  - **M8–M9:** `docker-compose.prod.yml`, `Caddyfile`, `.env.prod.example`, tested `pg_dump`/restore scripts, `DEPLOY.md`, `RUNBOOK.md`, `RESUME.md`, ADRs `0036`–`0044`.

## Known Limits

- No browser extension (by design). `getDisplayMedia` tab capture is Chrome/Edge-oriented and does not capture native Zoom/Teams desktop apps.
- Live diarization is strictly `"You"` (mic) vs `"Others"` (shared tab); real diarization runs post-meeting.
- Playwright `live.spec.ts` stubs `getDisplayMedia` and `getUserMedia` with empty `MediaStream` — it proves UI consent gate, WS lifecycle, live question input, and stop-to-meeting handoff, **not** OS tab-picker UX or real microphone PCM audio encoding.
- Default CI/Compose/loadtest run with `FakeLLMProvider`, `HashEmbedder`, and `FakeLiveTranscriber`. Real labeled audio under `evals/data/` and CPU Whisper profiling on the target VM remain next steps for production sign-off.
- Local branch `phase-4-live-deploy` was branched from `phase-3-rag-voice-web` (`92a0ed9`) rather than `main` because `main` had not yet merged Phase 3 and instructions prohibited touching `main`.
