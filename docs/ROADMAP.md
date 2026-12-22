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

- [ ] Permission-aware hybrid/vector retrieval over `embeddings` filtered by org membership & `meeting_permissions`
- [ ] Grounded answer generator enforcing timestamp citation links back to `transcript_segments`
- [ ] Voice Q&A endpoint: Whisper STT -> retrieval -> LLM answer -> Piper TTS audio response
- [ ] Text-only Q&A mode for live meetings
- [ ] Web frontend (`web/`): auth, org management, meeting list/upload, transcript & verified items review UI, Q&A interface
- [ ] Recording consent UI components and policy settings page
- [ ] Retrieval & citation evaluation harness in `evals/`

---

## Phase 4: Live WebSocket Pipeline, Observability, Evals in CI, Load Testing, Deploy

- [ ] WebSocket gateway receiving 16 kHz PCM audio with reconnection and resumable state in Redis
- [ ] Visible recording indicator and mandatory consent gate prior to stream start
- [ ] Silero VAD segmentation + `faster-whisper` (`tiny`/`base`/`small`) rolling window (2-4 s caption target)
- [ ] Live mic-vs-others / generic speaker labeling (upgraded post-meeting by Phase 2 diarization)
- [ ] Periodic (60-90 s) live extraction invoking the same guardrails, agents, and judge; only above-threshold items shown live
- [ ] Live-to-batch handoff triggering full Phase 2 post-meeting pipeline on meeting end
- [ ] OpenTelemetry tracing + Langfuse integration (per-agent latency, token cost, judge score)
- [ ] CI eval gate failing builds if WER, precision/recall, or judge Cohen's kappa regress
- [ ] Load testing (concurrent WebSocket streams + batch jobs), horizontal scaling docs, production deploy manifests
