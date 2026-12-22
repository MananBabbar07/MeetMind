# Resume Summary (Verified Metrics Only)

## One-Line Summary

Built **MeetMind**, a multi-tenant live + batch meeting intelligence platform with timestamp-cited verification, AES-256-GCM PII envelope encryption, permission-aware hybrid RAG, voice Q&A, and a Next.js 15 BFF web app.

## Bullet Points (100% Measured Numbers)

- Engineered a **FastAPI + PostgreSQL (`pgvector`) + Redis + Celery + Next.js 15** monorepo across 4 Alembic migrations with Argon2id auth, rotating refresh tokens, RBAC + meeting-level grants, atomic Lua quota enforcement, and append-only audit logs (**73 passing pytest tests, 90.62% coverage, strict `mypy` clean across 141 files**).
- Implemented an **8-stage resumable post-meeting pipeline** (normalization, `faster-whisper` STT, `pyannote` diarization fallback, injection quarantine, AES-256-GCM envelope-encrypted PII vault, 5 map-reduce agents, reviewer, and judge) with human approval revisions and Cohen's kappa evaluation (**synthetic CI eval: WER 0.0, action-item F1 1.0, decision F1 1.0, judge agreement 1.0**).
- Built **permission-aware hybrid RAG** (pgvector cosine + PostgreSQL `tsvector` GIN with RRF fusion, SQL-enforced tenant/grant/draft/quarantine filters before ranking) and optional internal **voice Q&A** (`faster-whisper` + `Piper`), enforcing **`permission_leak_rate = 0.0`** and **100% citation validity** (**recall@8 1.0, MRR 1.0, answer faithfulness 0.9** on synthetic multi-org evals).
- Delivered a **no-extension `/live` WebSocket gateway** (`getDisplayMedia` + `AudioWorklet` 16 kHz PCM16, `"You"`/`"Others"` channels, Redis resumable state, bounded backpressure queue, advisory-only live candidates, text-only live Q&A, automatic live-to-batch WAV handoff), sustaining **10 concurrent live sessions with 0 errors and p95 caption latency of 1081.74 ms** (fake ASR backend, 20-CPU Docker VM).
- Added **OpenTelemetry + Langfuse profile, Prometheus `/metrics`, Redis rate limiting, security headers/CSP, Caddy production deployment, and tested `pg_dump`/restore** (`47K` dump restored cleanly), plus **9 Vitest unit tests and 2 Playwright e2e flows** passing on patched **Next.js `15.5.31`**.

## Honest Limits & Future Work

- Tab audio capture relies on `getDisplayMedia` (Chrome/Edge-focused); native Zoom/Teams desktop apps are not captured.
- Live diarization is limited to `"You"` (mic) vs `"Others"` (shared tab); full speaker diarization runs post-meeting.
- CI evals and the 10-session load test use synthetic datasets and `FakeLLMProvider`/`FakeLiveTranscriber`; real labeled audio and live Whisper CPU profiling remain the next benchmark step before production SLA sign-off.
- A browser extension or native desktop helper could be added later as an alternate client reusing the exact same `WS /api/v1/live/ws` protocol and JWT endpoints.
