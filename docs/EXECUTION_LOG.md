# Execution Log

Chronological log of steps executed during Phase 1.

## Entry 001 — Environment inspection and prompt archival
- **What:** Inspected `e:\MeetMind` and checked installed CLI tooling (`python`, `uv`, `docker`, `docker compose`, `make`, `git`). Archived the verbatim Phase 1 prompt into `docs/PROMPTS.md`.
- **Why:** Understand available host tools before choosing how to execute tests/lint/compose, and ensure prompt reproducibility.
- **Alternatives rejected:** Assuming host Python 3.12 / `uv` / `make` were installed without checking.
- **Result:** Workspace initially contained only `.git` and a 1-line `README.md`. Host has Python 3.9.13, Docker 29.3.0, and `docker-compose.exe` (`uv` and `make` are absent on host PATH; Docker sandbox also denied reading `C:\Users\manan\.docker\config.json` for `docker compose` plugin discovery). All Python 3.12 / `uv` / `pytest` / `ruff` / `mypy` execution will run inside the Docker image built by Compose.
- **Files touched:** `docs/PROMPTS.md`, `docs/ROADMAP.md`, `docs/EXECUTION_LOG.md`.

## Entry 002 — Monorepo scaffold, Docker Compose, and Makefile
- **What:** Created `.gitignore`, `.env.example`, `docker-compose.yml` (`postgres` pgvector:pg16, `redis` 7-alpine, `backend`, `worker` with healthchecks), `Makefile`, `backend/Dockerfile` (multi-stage `base`/`runtime`/`dev` using Python 3.12 + `uv`), `backend/pyproject.toml`, `backend/alembic.ini`, `infra/postgres/init.sql`, `infra/README.md`, and `web/` + `evals/` placeholders.
- **Why:** Establish a reproducible local-first container runtime where all services, migrations, tests, lint, and type-checking work uniformly regardless of host Python version.
- **Alternatives rejected:** Host-local virtualenv (host only has Python 3.9.13 and no `uv`), single-stage Dockerfile (shipping dev deps into runtime image), SQLite for tests (hides PostgreSQL `pgvector`, JSONB, trigger, and concurrency behavior).
- **Result:** Scaffolding complete; `docker-compose.yml` defaults to `.env.example` so fresh clones boot without manual `.env` creation.
- **Files touched:** `.gitignore`, `.env.example`, `docker-compose.yml`, `Makefile`, `backend/Dockerfile`, `backend/pyproject.toml`, `backend/alembic.ini`, `infra/postgres/init.sql`, `infra/README.md`, `web/.gitkeep`, `evals/.gitkeep`.

## Entry 003 — Core FastAPI infrastructure and database models
- **What:** Implemented `config.py`, `logging.py` (`structlog` JSON), `errors.py` (uniform error envelope), `middleware.py` (`X-Request-ID` propagation + timing logs), async Redis helper, async SQLAlchemy 2 session/engine, and all ORM models (`users`, `organizations`, `memberships`, `org_invitations`, `meetings`, `meeting_participants`, `meeting_permissions`, `audit_log`, `org_quotas`, `org_usage`, `org_policies`, `transcripts`, `transcript_segments`, `action_items`, `decisions`, `open_questions`, `embeddings`).
- **Why:** Lock a stable multi-phase schema with multi-tenant `org_id` isolation, UUID primary keys, timezone-aware timestamps, non-native `StrEnum` check constraints, and `pgvector` HNSW cosine indexing.
- **Alternatives rejected:** Native PostgreSQL `ENUM` types (painful Alembic evolution), integer auto-increment PKs (leaks tenant volume and complicates distributed IDs), separate vector DB in Phase 1 (extra operational burden before scale demands it).
- **Result:** All core infrastructure and ORM models created with zero comments/docstrings and strict typing.
- **Files touched:** `backend/app/{__init__,config,logging,errors,middleware}.py`, `backend/app/cache/*.py`, `backend/app/db/*.py`, `backend/app/db/models/*.py`.

## Entry 004 — Alembic migration, security, authz, services, routes, worker, and seed
- **What:** Created `0001_initial_schema` (including `vector`/`pgcrypto` extensions, `audit_log` append-only trigger, and HNSW index on `embeddings`), Argon2id password hashing, JWT access + rotating refresh tokens with Lua-backed Redis reuse detection, central RBAC matrix and layered meeting-permission policy engine, FastAPI authz dependencies, services (`auth`, `orgs`, `meetings`, `audit`, `quotas`), REST routes, Celery worker with `flush_usage_counters`, provider-agnostic LLM Protocol, and idempotent demo seed script.
- **Why:** Complete all Phase 1 functional requirements with zero inline authorization checks and strict separation between routes, policies, and services.
- **Alternatives rejected:** Inline role checks inside route handlers (error-prone and untestable), non-atomic Redis read-modify-write for refresh rotation and quota drains (race conditions under concurrency).
- **Result:** All backend application modules implemented cleanly with zero comments/docstrings.
- **Files touched:** `backend/alembic/**`, `backend/app/security/*.py`, `backend/app/authz/*.py`, `backend/app/llm/*.py`, `backend/app/worker/*.py`, `backend/app/schemas/*.py`, `backend/app/services/*.py`, `backend/app/api/**/*.py`, `backend/app/main.py`, `backend/app/scripts/*.py`.

## Entry 005 — Documentation suite and ADRs 0001-0016
- **What:** Authored `README.md`, `docs/PROJECT.md`, `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, `docs/API.md`, `docs/SECURITY.md`, and 16 ADRs (`ADR-0001` through `ADR-0016`) covering monorepo layout, async SQLAlchemy, auth/token strategy, password hashing, RBAC model, meeting permissions, audit log design, quota design, LLM provider abstraction, task queue choice, vector store choice (`pgvector`), migration strategy, testing strategy, dependency management (`uv`), structured logging/errors, and org policy defaults. Removed the `# noqa` comment from `backend/alembic/env.py` by using explicit model imports.
- **Why:** Fulfill mandatory equal-priority documentation and ADR requirements so Phases 2-4 have complete architectural context.
- **Alternatives rejected:** Deferring docs until after verification, using wildcard imports with `# noqa`.
- **Result:** All core docs and ADRs complete; Docker Desktop was found stopped and launched.
- **Files touched:** `README.md`, `docs/PROJECT.md`, `docs/ARCHITECTURE.md`, `docs/DATA_MODEL.md`, `docs/API.md`, `docs/SECURITY.md`, `docs/decisions/ADR-0001..0016-*.md`, `backend/alembic/env.py`.

## Entry 006 — Tests, CI, handoff docs, and style check; blocked on Docker daemon
- **What:** Added unit and integration test suites (`tests/unit/*`, `tests/integration/*`), `.github/workflows/ci.yml`, updated `docs/ROADMAP.md`, authored `docs/HANDOFF_PHASE_1.md`, and scanned all Python files for comment lines and docstrings (zero found). Attempted to start Docker Desktop and verify `docker compose up -d --build --wait`.
- **Why:** Complete all Phase 1 deliverables and execute live end-to-end verification before handoff.
- **Alternatives rejected:** Running tests on host Python 3.9.13 or WSL Python 3.10.12 (violates Python 3.12 + `uv` + real Postgres `pgvector` / Redis environment constraint); installing Python 3.12 / Postgres / Redis directly onto the host.
- **Result:** All code, tests, CI, Makefile, docs, and ADRs are in place and unstaged. Live verification (`compose up`, `alembic upgrade/downgrade`, `seed`, `pytest --cov`, `ruff`, `mypy`) is currently blocked because Docker Desktop's daemon (`npipe:////./pipe/dockerDesktopLinuxEngine`) is stopped and `com.docker.service` is stopped; launching `Docker Desktop.exe` from this non-interactive shell did not bring up the engine.
- **Files touched:** `backend/tests/**/*.py`, `.github/workflows/ci.yml`, `docs/ROADMAP.md`, `docs/HANDOFF_PHASE_1.md`, `docs/EXECUTION_LOG.md`.

## Entry 007 — Phase 1 verification, hardening, and zero type-ignore cleanup
- **What:** Verified Docker daemon (`29.3.0`), booted Phase 1 Compose stack, diagnosed and fixed Phase 1 issues: (1) upgraded `redis>=6.1.0,<8.0.0` and removed conflicting `types-redis` so `kombu==5.7.0` works and `worker` starts healthy; (2) added `str_enum_type(..., values_callable=...)` so SQLAlchemy stores lowercase `StrEnum` values matching Alembic check constraints; (3) updated test/seed emails from reserved `.test`/`.local` TLDs to `*.example.com` so Pydantic `EmailStr` accepts them; (4) replaced `HTTP_422_UNPROCESSABLE_ENTITY` with `HTTP_422_UNPROCESSABLE_CONTENT`; (5) gated raw `invite_token` behind `settings.environment == "local"` with a production-env test; (6) replaced `QuotaService.check_and_consume` with a single atomic Redis Lua reserve script (`_RESERVE_SCRIPT`) preserving `base + pending` across flushes via `_DRAIN_HASH_SCRIPT`, plus an `asyncio.gather` concurrency test (20 parallel calls, limit 5 -> exactly 5 succeed); (7) added `backend/typings/celery/__init__.pyi` and typed Redis helpers in `app/cache/redis.py` to eliminate every `# type: ignore` comment across `app/` and `tests/`; (8) generated and kept `backend/uv.lock`.
- **Why:** Complete blocking Step 0 before starting Phase 2 work and enforce the zero-comment / zero-`# type: ignore` constraint.
- **Alternatives rejected:** Pinning older `celery`/`kombu` to keep `redis 5.x`, keeping `# type: ignore` pragmas, leaving non-atomic quota checks.
- **Result:** Real outputs recorded below:
  - `docker compose ps`: `backend` healthy, `postgres` healthy, `redis` healthy, `worker` healthy.
  - `alembic downgrade base` -> `alembic upgrade head`: succeeded cleanly.
  - `python -m app.scripts.seed`: `{"org_slug": "meetmind-demo", "users": 4, "event": "seed_completed"}`.
  - `pytest --cov=app --cov-report=term-missing`: `37 passed in 25.81s`, initial `TOTAL 1748 stmts, 314 miss, 82%` (note: greenlet async coverage config not yet enabled in `pyproject.toml`; adding `concurrency = ["greenlet", "thread"]` in Phase 2).
  - `ruff check app tests alembic`: `All checks passed!`.
  - `ruff format --check app tests alembic`: `75 files already formatted`.
  - `mypy app`: `Success: no issues found in 60 source files`.
- **Files touched:** `backend/pyproject.toml`, `backend/uv.lock`, `backend/Dockerfile`, `backend/typings/celery/__init__.pyi`, `backend/app/cache/redis.py`, `backend/app/db/models/{mixins,org,meeting,pipeline}.py`, `backend/app/errors.py`, `backend/app/authz/policies.py`, `backend/app/middleware.py`, `backend/app/api/routes/{health,orgs}.py`, `backend/app/security/token_store.py`, `backend/app/services/quotas.py`, `backend/app/scripts/seed.py`, `backend/alembic/versions/0001_initial_schema.py`, `backend/tests/**`.

## Entry 008 — Phase 2 implementation and end-to-end verification
- **What:** Implemented full Phase 2 batch post-meeting pipeline across Compose (`ghcr.io/coollabsio/minio:latest` S3 storage + `worker-ml` Dockerfile target + `default`/`ml` Celery queues), Alembic migration `0002_phase2_pipeline`, `Storage` Protocol (`S3Storage` + `LocalStorage` + magic-byte validation), `AudioNormalizer` (`ffmpeg` / WAV fallback), `Transcriber` (`faster-whisper` / stub), `Diarizer` (`pyannote.audio` 3.1 graceful fallback + max-overlap word alignment), `Embedder` (`BAAI/bge-small-en-v1.5` / `HashEmbedder` + speaker-turn chunking), `LLMProvider` adapters (`OpenAICompatibleProvider`, `OllamaProvider`, `FakeLLMProvider` with retries/backoff/cost/structured output repair), guardrails (reversible PII vault, heuristic + optional LLM injection quarantine, `<untrusted_transcript>` wrapper, strict citation validator), versioned prompts (`app/agents/prompts/*`), 5 extraction agents + reviewer + judge (`JUDGE_LLM_*`), human approval/edit/revision/bulk-approve/finalize API, Cohen's kappa API + CLI, `evals/` harness + synthetic dataset + CI gates, demo script, and complete docs (`PIPELINE.md`, `EVALS.md`, `HANDOFF_PHASE_2.md`, `ADR-0017`..`ADR-0029`, updated core docs).
- **Why:** Deliver the verified, timestamp-grounded, permission-scoped batch pipeline core for Phases 3 and 4 to reuse.
- **Alternatives rejected:** Single monolithic API+ML Docker image, using `minio/minio:latest` (pull access denied on host) or `quay.io/minio/minio:latest` (401 without login), leaving `# type: ignore` pragmas in place, dropping tests/evals onto real network LLMs in default CI.
- **Result:** Real verification outputs after final fixes (`ck_meetings_meeting_status` drop ordering, resume transition straight from `failed`, separate `SPEAKER_03` turn for open question, strict typed ORM queries & `ChunkableSegment` read-only Protocol properties):
  - `docker compose ps`: `backend`, `minio`, `postgres`, `redis`, `worker` all healthy.
  - `alembic downgrade base` (`0002 -> 0001 -> base`) -> `alembic upgrade head` (`base -> 0001 -> 0002`): passed cleanly.
  - `python -m app.scripts.seed`: `{"org_slug": "meetmind-demo", "users": 4, "event": "seed_completed"}`.
  - `pytest --cov=app --cov-report=term-missing --cov-fail-under=85`: `56 passed in 29.80s`, `TOTAL 3892 stmts, 422 miss, 89.16%` coverage.
  - `python -m evals.runner --mode ci`: `passed: true`, `wer: 0.0`, `action_items: P=1.0 R=1.0 F1=1.0 (2/2)`, `decisions: P=1.0 R=1.0 F1=1.0 (2/2)`, `judge agreement: 1.0 (3 samples, kappa null due to zero variance)`.
  - `python -m app.scripts.demo`: `upload_status: awaiting_approval`, all 8 stages completed (`normalize`, `transcribe`, `diarize`, `guardrails`, `agents`, `reviewer`, `judge`, `awaiting_approval`), `llm_calls: 11`, `action_items: 1`, `decisions: 1`, `open_questions: 1`, `approved_count: 2`, `final_status: finalized`, `embeddings_stored: 4`.
  - `ruff check app tests alembic`: `All checks passed!`.
  - `ruff format --check app tests alembic`: `126 files already formatted`.
  - `mypy app`: `Success: no issues found in 103 source files`.
  - Comment audit (`tokenize.COMMENT` across `app/`, `tests/`, `alembic/`, `evals/`): `COMMENTS_FOUND: 0`.
- **Files touched:** `docker-compose.yml`, `Makefile`, `.env.example`, `.github/workflows/ci.yml`, `backend/Dockerfile`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/alembic/env.py`, `backend/alembic/versions/0002_phase2_pipeline.py`, `backend/app/**`, `backend/tests/**`, `evals/**`, `README.md`, `docs/**`.

## Entry 009 — Phase 3 retention, hybrid RAG, Q&A, voice service, Next.js web UI, and verification
- **What:** Completed Phase 3 on branch `phase-3-rag-voice-web` (`main` untouched, nothing pushed): Step 0 retention/purge (`audio_retention_days`, `transcript_retention_days`, hourly Celery beat task) and owner/admin hard `DELETE /meetings/{id}` (deleting Storage objects, DB rows, and citing `qa_messages` while preserving content-free `audit_log`); migration `0003_phase3_retention_rag_qa` (`search_vector` stored `tsvector` + GIN index, `qa_sessions`, `qa_messages`, `qa_message_meetings`, voice quotas); single SQL permission query builder (`app/retrieval/query_builder.py`) + pgvector/FTS RRF fusion + `Reranker` Protocol; `QAService` with PII vault integration, `<untrusted_transcript>`, citation validation with single retry, explicit `"Not found in your meetings."` fallback, action-item/decision routing; internal `voice/` microservice (`faster-whisper` + `Piper`, `ml` profile, `X-Internal-Token`) + `VoiceClient` Protocol (`text`/`speech` delivery, TTS cache); Next.js 15 App Router web app (`web/`) with BFF auth (`httpOnly` refresh cookie, in-memory access token), OpenAPI typegen, all pages, `RecordingConsentNotice`, light/dark theme, Vitest, Playwright e2e; extended `evals/` retrieval suite with adversarial permission-negative checks; added OpenAPI generated-types freshness CI gate, `web/.dockerignore`, `.gitignore` Node ignores, `ADR-0030`..`ADR-0035`, `RAG.md`, `WEB.md`, `HANDOFF_PHASE_3.md`, and updated core docs.
- **Why:** Deliver full retention/deletion compliance, permission-safe hybrid RAG with timestamp citations, optional voice Q&A, and a working web application without starting Phase 4.
- **Alternatives rejected:** Committing `node_modules`/`.next` or skipping `.dockerignore` (overwrote Alpine `node_modules` and pushed >434 MB Docker build context); leaving Next.js standalone bound to container hostname (failed `127.0.0.1` healthcheck); skipping TanStack Query invalidation after meeting delete (showed stale deleted row on redirect).
- **Result:** Real verification outputs:
  - `docker compose ps`: `backend`, `minio`, `postgres`, `redis`, `web`, `worker` all healthy.
  - `alembic upgrade 0003 -> downgrade 0002 -> upgrade 0003`: passed cleanly.
  - `python -m app.scripts.seed`: `{"org_slug": "meetmind-demo", "users": 4, "event": "seed_completed"}`.
  - `pytest --cov=app --cov-fail-under=85`: `60 passed in 38.48s`, `TOTAL 4550 stmts, 471 miss, 89.65%` coverage.
  - `evals.runner --mode ci`: `passed: true`, `wer: 0.0`, `action_items: P=1.0 R=1.0 F1=1.0 (2/2)`, `decisions: P=1.0 R=1.0 F1=1.0 (2/2)`, `judge: agreement=1.0 (3 samples, kappa null zero variance)`, `retrieval: recall_at_k=1.0, mrr=1.0, citation_validity_rate=1.0, answer_faithfulness=0.9, permission_leak_rate=0.0 (0 leaks)`.
  - `mypy app`: `Success: no issues found in 117 source files`.
  - `ruff check app tests alembic /evals`: `All checks passed!`.
  - `ruff format --check app tests alembic /evals`: `148 files already formatted`.
  - Comment/docstring/pragma audit (148 Python files + `voice/app.py`): `COMMENTS: 0 DOCSTRINGS: 0 PRAGMAS: 0`.
  - Voice Q&A + hard delete smoke (`build_storage`): `voice_status: 200`, `voice_delivery: "speech"`, `voice_tts_url: true`, `storage_exists_before: true`, `delete_status: 204`, `get_after_delete: 404`, `storage_exists_after: false`, `retrieval_after_delete_citations: 0`, `retrieval_after_delete_answer: "Not found in your meetings."`.
  - `web`: `prettier --check` clean, `eslint` clean, `tsc --noEmit` clean, `vitest run` `2 passed (2)` / `4 passed (4)`, `next build` 15/15 pages compiled, TypeScript regex audit 0 hits (comments/`any`/`@ts-ignore`).
  - Playwright e2e (`npm run e2e`): `1 passed (4.7s)` (login -> upload WAV with consent -> `awaiting_approval` -> bulk approve -> finalize & embed -> ask text question -> click timestamp citation -> delete meeting -> removed from list).
- **Files touched:** `.gitignore`, `.env.example`, `docker-compose.yml`, `Makefile`, `.github/workflows/ci.yml`, `README.md`, `docs/**`, `backend/**`, `voice/**`, `evals/**`, `web/**`.

## Entry 010 — Phase 4 complete: hardening, live WS pipeline, /live web UI, observability, evals, load test, deploy
- **What:** Executed milestones M0–M9 on branch `phase-4-live-deploy` (branched from `phase-3-rag-voice-web` at `92a0ed9` since `main` had not merged Phase 3 and instructions prohibited touching `main`; nothing pushed):
  - **M0:** Upgraded `next` & `eslint-config-next` to `15.5.31` (resolving CVE-2025-66478); added AES-256-GCM envelope encryption (`app/security/encryption.py`, `KeyProvider`/`EnvKeyProvider`) for `pii_mappings` dropping plaintext `original_value` (migration `0004_phase4_hardening_and_live`, clearing pre-0004 rows); added `EmailSender` Protocol (`console`, `smtp`, `fake`) suppressing raw `invite_token` outside `test`; added `consent_records` table and enforcement on upload and live start.
  - **M1–M2:** Added `WS /api/v1/live/ws` (`app/live/*`: first-message auth, in-band refresh, monotonic binary `[4B seq BE][1B channel][PCM16]`, Redis resumable state TTL `600s`, bounded queue with `degraded` backpressure, concurrency & quota checks, chunked PCM persistence, `StablePrefixFinalizer`, `live_draft` transcript superseded by batch, `asyncio.Lock` guarding shared `AsyncSession`); added `POST /live/transcribe-window` in `voice/app.py`; live agent cycles reusing existing guardrails/agents/judge (advisory-only candidates + dedup); text-only live Q&A; stop-to-batch WAV handoff.
  - **M3:** Built `/live` page + framework-free `web/src/lib/live-client/*` + `public/pcm-worklet.js` + Vitest + Playwright `live.spec.ts` (with `getDisplayMedia` stub).
  - **M4:** Added optional OTel SDK (`app/observability/telemetry.py`), Prometheus `/metrics` (`app/observability/metrics.py`), `infra/otel/collector-config.yaml`, `request_id`/`trace_id` correlation, and `docs/OBSERVABILITY.md`.
  - **M5:** Added `evals/live_eval.py` integrated into `evals/runner.py` and `evals/thresholds.json`.
  - **M6:** Added `loadtest/live_k6.js` and measured 10-session concurrent live WS load test in `docs/LOAD_TEST.md` (Python `websockets` driver since `k6` is absent locally).
  - **M7:** Added Redis Lua rate limiting (`app/security/rate_limit.py`), API/web/Caddy security headers + CSP, CI security scan job (`gitleaks`, `npm audit`, `pip-audit`, `trivy`).
  - **M8–M9:** Added `docker-compose.prod.yml`, `infra/caddy/Caddyfile`, `.env.prod.example`, `infra/scripts/{backup,restore}.sh`, `Makefile` (`up-obs`, `loadtest`, `deploy-check`), `DEPLOY.md`, `RUNBOOK.md`, `RESUME.md`, `HANDOFF_PHASE_4.md`, ADRs `0036`–`0044`, and updated `README.md` + core docs.
- **Why:** Complete MeetMind Phase 4 with honest measured metrics, zero extensions, and production-ready hardening.
- **Alternatives rejected:** Keeping plaintext `pii_mappings.original_value`; query-string JWTs on WebSocket; Kubernetes for single-VM beta scale; running Whisper inside FastAPI workers; persisting live advisory items as approved batch rows.
- **Result:** Real verified outputs:
  - `alembic 0003 -> 0004 -> 0003 -> 0004`: passed cleanly (pre-0004 rows cleared so decryption never sees empty nonces).
  - `docker compose ps`: `backend`, `minio`, `postgres`, `redis`, `web` (`next@15.5.31`, 16/16 pages), `worker` all healthy.
  - `pytest --cov=app --cov-fail-under=85`: `73 passed in 60.78s`, `TOTAL 5746 stmts, 573 miss, 90.03%` coverage.
  - `mypy app`: `Success: no issues found in 141 source files`.
  - `ruff check` & `ruff format --check app tests alembic /evals`: `All checks passed!`, `177 files already formatted`.
  - Python comment/docstring/pragma audit (177 files + `voice/app.py`): `COMMENTS: 0 DOCSTRINGS: 0 PRAGMAS: 0`.
  - `evals.runner --mode ci`: `passed: true`, `wer=0.0`, `action_items F1=1.0 (2/2)`, `decisions F1=1.0 (2/2)`, `judge agreement=1.0`, `retrieval: recall_at_k=1.0, mrr=1.0, citation_validity_rate=1.0, answer_faithfulness=0.9, permission_leak_rate=0.0`, `live: caption_latency_p50_ms=0.08, caption_latency_p95_ms=0.13, live_vs_batch_wer_delta=0.0, live_item_precision=1.0, resume_correctness_rate=1.0`.
  - `web`: `prettier --check`, `eslint`, `tsc --noEmit` clean; `vitest run` `4 files / 9 tests passed`; TS regex audit 0 hits; Playwright e2e **`2 passed (4.9s)`** (`live.spec.ts` `2.4s`, `meetmind.spec.ts` `3.9s`).
  - Load test (`10` concurrent WS sessions, `FakeLiveTranscriber`, 20-CPU Docker VM): `total_time_s=2.37`, `captions=20`, `errors=0`, `latency_p50_ms=95.54`, `latency_p95_ms=1081.74`, `latency_p99_ms=1081.74`; `backend` `CPU=47.06%, MEM=375.6MiB`.
  - `docker-compose.prod.yml` validation: `PROD_CONFIG_EXIT=0`.
  - Backup & restore test: `47K` gzipped `pg_dump` restored cleanly into `meetmind_restore_test` (`SELECT count(*) FROM users;` = `4`).
- **Files touched:** `.github/workflows/ci.yml`, `.env.prod.example`, `Makefile`, `README.md`, `docker-compose.prod.yml`, `infra/**`, `loadtest/**`, `evals/**`, `voice/app.py`, `backend/**`, `web/**`, `docs/**`.
