# Handover: Phase 3 -> Phase 4

## Final State

Phases 1, 2, and 3 are implemented on branch `phase-3-rag-voice-web` (`main` untouched, nothing pushed). Zero comments, docstrings, `# type: ignore`, `any`, or `@ts-ignore` across backend and web.

## What Is Done in Phase 3

- **Step 0 Retention & Hard Delete:** `audio_retention_days` (default `30`, `0` = purge after processing) and `transcript_retention_days` (default `null`) in `org_policies`; `audio_purged`/`transcript_purged` on `meetings`; hourly Celery beat task `purge_expired_audio_task`; owner/admin-only `DELETE /meetings/{id}` removing Storage objects + all rows + citing `qa_messages` while preserving content-free `audit_log`.
- **Hybrid Retrieval & Migration `0003`:** Stored `tsvector` column + GIN index on `embeddings`, `qa_sessions`, `qa_messages`, `qa_message_meetings`, `max_voice_seconds`/`voice_seconds_used`. Single SQL permission query builder (`app/retrieval/query_builder.py`), RRF fusion (`k=60`), `Reranker` Protocol (`NoOpReranker`), env-tunable cutoffs.
- **Grounded Q&A & Voice:** `QAService` with PII redaction to LLM, authorized de-redaction, `<untrusted_transcript>` blocks, structured citation validation with single retry, explicit `"Not found in your meetings."` fallback, action-item/decision query routing, `VoiceClient` Protocol (`HttpVoiceClient` + `FakeVoiceClient`), standalone `voice/` microservice (`ml` profile, shared `X-Internal-Token`), `text`/`speech` delivery, TTS caching without storing question audio, Q&A + voice quota accounting.
- **Web UI (`web/`):** Next.js 15 App Router + strict TS + Tailwind + TanStack Query + BFF auth + OpenAPI generator + all pages (`/login`, `/register`, `/meetings`, `/meetings/[id]`, `/ask`, `/orgs`, `/admin`) + reusable `RecordingConsentNotice` + light/dark theme + Vitest + Playwright e2e.
- **Evals & CI:** Extended `evals/` with synthetic multi-meeting retrieval + adversarial permission-negative corpus measuring `recall@k`, `MRR`, `citation_validity_rate`, `answer_faithfulness`, and `permission_leak_rate` (hard CI gate `== 0.0`). Updated `Makefile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `demo.py`, and docs/ADRs (`ADR-0030`..`ADR-0035`).

## Deferred to Phase 4

- Live WebSocket 16 kHz PCM gateway with reconnection/resumable Redis state
- Silero VAD + rolling `faster-whisper` live captions (2-4 s target)
- Live extraction reusing batch guardrails/agents/judge & live-to-batch handoff
- Browser extension / desktop capture reusing `RecordingConsentNotice` and direct FastAPI JWT endpoints
- OpenTelemetry + Langfuse tracing/cost dashboards
- Load testing and production deployment manifests

## Open Risks & Deviations

- `next@15.1.7` emits an npm security advisory warning (`CVE-2025-66478`) during `npm install`; upgrade to a patched Next.js 15.x release before production deployment (Phase 4 deploy step).
- Default CI and Compose run with `LLM_PROVIDER=fake`, `EMBEDDING_BACKEND=hash`, and `VOICE_BACKEND=fake`; real `worker-ml` and `voice` Docker builds are gated to `workflow_dispatch` (`profiles: ["ml"]`) and have not been benchmarked with real weights/GPU in CI.
- Real audio evaluation corpora are not yet supplied under `evals/data/`; synthetic transcripts/audio and `FakeLLMProvider` validate wiring and `permission_leak_rate == 0.0`, while real WER/F1/kappa thresholds await labeled recordings.
- Playwright e2e tests `delivery=text` Q&A via UI; `delivery=speech` and real `MediaRecorder` microphone capture depend on browser mic permissions and the optional `voice` microservice.

## Exact Inputs Phase 4 Needs

1. Live WebSocket target concurrency & caption latency SLA confirmation
2. Langfuse / OpenTelemetry collector endpoint env vars
3. Real labeled meeting audio dropped under `evals/data/` to tighten WER/F1/kappa CI gates
4. Target deployment environment (single VM Docker Compose vs Kubernetes)

## Ready-to-Paste Context Summary for Phase 4 Prompt

```text
MeetMind Phases 1, 2, and 3 are complete on branch phase-3-rag-voice-web in e:\MeetMind (main untouched). Stack: FastAPI, PostgreSQL 16 + pgvector (migrations 0001-0003), Redis 7, MinIO S3 (ghcr.io/coollabsio/minio:latest), Celery (default + ml profile), optional voice microservice (faster-whisper + Piper, ml profile, X-Internal-Token), Next.js 15 web app (BFF auth with httpOnly refresh cookie, in-memory access token, TanStack Query, OpenAPI codegen).

Key invariants: zero comments/docstrings/# type: ignore in Python and zero comments/any/@ts-ignore in TypeScript; authorization only via require_org_permission / require_meeting_permission; hybrid retrieval permission filter lives solely in app/retrieval/query_builder.py with permission_leak_rate == 0.0 enforced in evals; QA supports delivery=text (reuse for live mode!) and delivery=speech; hard DELETE /meetings/{id} is owner/admin only. Phase 4 extension should authenticate against /api/v1/auth/* JWT endpoints directly and reuse RecordingConsentNotice.

Read docs/HANDOFF_PHASE_3.md, docs/RAG.md, docs/WEB.md, docs/PIPELINE.md, docs/SECURITY.md, and ADR-0001..0035 before writing code. Now implement Phase 4 only.
```
