# MeetMind Roadmap

## Phase 1: Foundation, Auth, RBAC, Schema, Infrastructure

- [x] Repository layout: `backend/`, `web/`, `infra/`, `docs/`, `evals/`, `.gitignore`, `.env.example`
- [x] Container orchestration: `docker-compose.yml` (`postgres` with `pgvector`, `redis`, `backend`, `worker`) with healthchecks
- [x] Backend packaging: `pyproject.toml`, `uv.lock`, Python 3.12, `uv`, `ruff`, `mypy --strict`, `pytest`, `pytest-cov`
- [x] Core app foundation: FastAPI factory, `pydantic-settings`, `structlog` JSON logging, request ID middleware, consistent error envelopes, health & readiness endpoints
- [x] Database schema & Alembic migration `0001_initial_schema`
- [x] Auth & session security: register, login, refresh (rotating + reuse detection), logout, Argon2id, JWT, Redis revocation
- [x] Organizations & RBAC: central permission matrix (`owner`, `admin`, `member`, `guest`), `invite_token` gated to `ENVIRONMENT=local`
- [x] Meeting-level permissions: `owner`/`editor`/`viewer` grants via FastAPI dependencies only
- [x] Audit logging: automatic append-only DB trigger + API
- [x] Quotas & usage tracking: atomic Redis Lua reserve script, flush to Postgres, HTTP 429, concurrency test
- [x] LLM provider interface + Celery worker + seed script + Makefile + CI
- [x] Phase 1 verification (`alembic`, `seed`, `pytest`, `ruff`, `mypy --strict`, zero `# type: ignore`)

---

## Phase 2: Batch Upload, STT, Diarization, Agents, Reviewer, Judge, Guardrails

- [x] Storage Protocol with S3/MinIO (default) and local filesystem adapters + magic-byte validation (`wav`, `mp3`, `m4a`, `ogg`, `webm`, `mp4`)
- [x] Separate `worker-ml` Docker target & Celery queues (`default`, `ml` concurrency 1)
- [x] Audio normalization (`ffmpeg` 16 kHz mono WAV + `WavPassThroughNormalizer` fallback)
- [x] STT adapter (`faster-whisper` `small` int8 CPU default + `StubTranscriber`) with word timestamps, VAD, language auto-detect
- [x] Diarization adapter (`pyannote.audio` 3.1 + graceful `"Speaker"` fallback) & max-overlap word alignment
- [x] Guardrails: Presidio/regex reversible PII vault, heuristic + optional LLM injection quarantine, `<untrusted_transcript>` blocks, strict timestamp citation validator
- [x] Concrete LLM adapters (`OpenAICompatibleProvider`, `OllamaProvider`, `FakeLLMProvider`) with retries, backoff, cost accounting, Pydantic structured output repair
- [x] Versioned prompts (`app/agents/prompts/*`) + 5 map-reduce agents (`summarizer`, `action_item`, `decision`, `open_question`, `sentiment`)
- [x] Independent `reviewer` agent & `judge` agent (`JUDGE_LLM_*`) flagging `needs_review`
- [x] Human approval API (`approve`, `reject`, `edit` with `item_revisions`, `bulk-approve`, `finalize`) + immutable finalized items + re-embed on edit
- [x] Embeddings service (`BAAI/bge-small-en-v1.5` / `HashEmbedder`, 384-dim speaker-turn windowed chunks)
- [x] Cohen's kappa tooling (API endpoint + CLI `app.scripts.kappa`)
- [x] Eval harness (`evals/`), synthetic dataset, `thresholds.json`, `make eval`, CI eval gate + optional ML eval job
- [x] Alembic migration `0002_phase2_pipeline`
- [x] Unit & integration tests (storage, LLM adapters, alignment, guardrails, agents, state machine, kappa, full pipeline, resume-after-failure, authz)
- [x] Docs (`PIPELINE.md`, `EVALS.md`, `HANDOFF_PHASE_2.md`, `ADR-0017`..`ADR-0029`, updated core docs)
- [x] Final end-to-end Phase 2 verification output recorded in `EXECUTION_LOG.md`

---

## Phase 3: Permission-Aware RAG, Voice Q&A, Web App Core

- [x] Retention & hard deletion: `audio_retention_days`/`transcript_retention_days`, hourly Celery purge job, owner/admin hard `DELETE /meetings/{id}` cascading storage + DB + Q&A references
- [x] Migration `0003_phase3_retention_rag_qa` (`search_vector` GIN, `qa_sessions`, `qa_messages`, `qa_message_meetings`, voice quotas)
- [x] Permission-aware hybrid retrieval over `embeddings` filtered solely in `app/retrieval/query_builder.py` (pgvector + FTS RRF fusion, `Reranker` Protocol)
- [x] Grounded answer generator (PII policy, `<untrusted_transcript>`, citation reject+retry, insufficient-evidence fallback, action-item/decision queries)
- [x] Internal `voice` microservice (`faster-whisper` + `Piper`, `ml` profile) + `VoiceClient` Protocol + `text`/`speech` delivery + TTS caching
- [x] Text-only Q&A mode (`delivery=text`) for live meetings
- [x] Web frontend (`web/`): Next.js 15 BFF auth, OpenAPI codegen, org/member/invite management, meeting list/upload, transcript & verified items review UI, Ask page (text + mic + citations), admin pages (audit, policies, quotas, kappa), light/dark theme
- [x] Recording consent UI component (`RecordingConsentNotice`) and policy settings page
- [x] Retrieval & citation evaluation harness in `evals/` (`permission_leak_rate == 0.0` hard CI gate), extended `demo.py`, `Makefile`, CI, docs, and `ADR-0030`..`ADR-0035`

---

## Phase 4: Live WebSocket Pipeline, Observability, Evals in CI, Load Testing, Deploy

- [x] M0: Patched `next@15.5.31` (CVE-2025-66478), AES-256-GCM envelope encryption for `pii_mappings`, `EmailSender` Protocol (`SMTP`/`console`/`fake`), `consent_records` table + upload/live enforcement, migration `0004`
- [x] M1: WebSocket gateway (`WS /api/v1/live/ws`), first-message auth + in-band refresh, Redis resumable state (TTL `600s`), bounded queue + `degraded` backpressure, concurrency & quota limits, chunked PCM persistence, `voice` `/live/transcribe-window`, `StablePrefixFinalizer`
- [x] M2: Live agent cycle reusing batch guardrails/agents/judge (advisory-only candidates + dedup), text-only live Q&A, stop-to-batch WAV handoff superseding `live_draft`
- [x] M3: `/live` page (`getDisplayMedia` + mic + `AudioWorklet`), framework-free `web/src/lib/live-client`, Vitest unit tests, Playwright `live.spec.ts`
- [x] M4: Optional OpenTelemetry SDK, `infra/otel/collector-config.yaml`, Langfuse profile docs, Prometheus `/metrics`, request-ID/trace-ID correlation
- [x] M5: Live eval metrics (`evals/live_eval.py`) integrated into `evals/runner.py` and `evals/thresholds.json`
- [x] M6: `loadtest/live_k6.js` + measured 10-session concurrent live WS benchmark (`docs/LOAD_TEST.md`)
- [x] M7: Redis Lua rate limiting, security headers & CSP (`middleware.py`, `next.config.mjs`, `Caddyfile`), CI security scan job (`gitleaks`, `npm audit`, `pip-audit`, `trivy`)
- [x] M8: `docker-compose.prod.yml`, `Caddyfile`, `.env.prod.example`, tested `pg_dump`/restore scripts, `DEPLOY.md`, `RUNBOOK.md`
- [x] M9: Portfolio `README.md`, `docs/RESUME.md` (measured metrics only), `docs/HANDOFF_PHASE_4.md`, ADRs `0036`–`0044`
