# Handover: Phase 1 -> Phase 2

## Final State

Phase 1 (foundation, multi-tenant schema, auth, orgs, RBAC, meeting permissions, append-only audit log, Redis-backed quotas, Celery worker, CI, Makefile, and documentation/ADRs) is implemented in full as unstaged working-tree changes in `e:\MeetMind`.

No `git add`, `git commit`, or `git push` commands were run. No Phase 2 pipelines or agents were started.

## How to Run Locally

Ensure Docker Desktop is running, then from the repository root:

```bash
make up
make migrate
make seed
make test
make lint
```

Without `make` (e.g., Windows PowerShell):

```powershell
docker compose up -d --build --wait
docker compose exec -T backend alembic upgrade head
docker compose exec -T backend python -m app.scripts.seed
docker compose exec -T backend pytest --cov=app --cov-report=term-missing
docker compose exec -T backend ruff check app tests alembic
docker compose exec -T backend ruff format --check app tests alembic
docker compose exec -T backend mypy app
```

Demo seed credentials (`SEED_DEFAULT_PASSWORD`, default `DemoPassword123!`):
- `owner@meetmind.local` (`owner`)
- `admin@meetmind.local` (`admin`)
- `member@meetmind.local` (`member`)
- `guest@meetmind.local` (`guest`)

## What Is Done

- Monorepo layout (`backend/`, `web/`, `infra/`, `docs/`, `evals/`)
- Docker Compose (`postgres` pgvector:pg16, `redis` 7-alpine, `backend`, `worker`) with healthchecks and `.env.example`
- FastAPI app factory, `pydantic-settings`, `structlog` JSON logging, `X-Request-ID` middleware, uniform error envelopes, `/health/live` and `/health/ready`
- Full SQLAlchemy 2 async schema + Alembic `0001_initial_schema` covering all Phase 1 tables plus reserved Phase 2-4 tables (`transcripts`, `transcript_segments`, `action_items`, `decisions`, `open_questions`, `embeddings` with `vector(384)` HNSW cosine index)
- Append-only `audit_log` enforced by PostgreSQL trigger `trg_audit_log_append_only`
- Auth flows: register, login, refresh (atomic Lua rotation + family reuse detection), logout (Redis revocation), `/me`, Argon2id password hashing
- Org lifecycle: create, list, read, update, invite (hashed opaque token), accept (email-verified), change role, remove member, last-owner protection
- Central RBAC matrix (`owner`, `admin`, `member`, `guest`) + layered meeting permissions (`owner`, `editor`, `viewer`) enforced strictly via FastAPI dependencies
- Quotas & usage tracking: `org_quotas`, Redis hot counters (`usage:{org_id}:{date}`), atomic Lua flush to Postgres `org_usage`, Celery flush task, HTTP `429 QUOTA_EXCEEDED`
- Provider-agnostic `LLMProvider` Protocol + env configuration (`ollama` / `openai`)
- Idempotent seed script creating demo org, 4 role users, policy, quota, and sample meeting with grants
- Unit + integration test suite targeting 85%+ coverage
- GitHub Actions CI (`ruff`, `ruff format`, `mypy --strict`, migration upgrade/downgrade/upgrade, `pytest --cov-fail-under=85`, Docker runtime + dev builds)
- Full documentation suite + ADRs `0001`-`0016` + `EXECUTION_LOG.md` + `PROMPTS.md`

## What Is Deferred to Later Phases

- **Phase 2:** audio upload API & object storage, `faster-whisper` batch STT, `pyannote.audio` diarization, Presidio PII redaction, prompt-injection detection, concrete `LLMProvider` adapters (`ollama`, `openai`), extraction agents, reviewer agent, LLM judge + Cohen's kappa, human approve/edit API, embedding generation into `embeddings`
- **Phase 3:** permission-aware RAG retrieval, Whisper -> RAG -> LLM -> Piper TTS voice Q&A, web UI (`web/`)
- **Phase 4:** live WebSocket 16 kHz PCM gateway, Silero VAD, rolling captions, live extraction filtering, OpenTelemetry + Langfuse, CI eval gates, load testing, production deployment manifests

## Open Risks & Notes

- **Verification status:** Check `docs/EXECUTION_LOG.md` for live Docker/pytest/ruff/mypy verification results; Docker Desktop was stopped on this host during initial implementation.
- **No `uv.lock` committed yet:** Generate and commit `backend/uv.lock` after first dependency review for strict hash pinning.
- **Invite tokens returned in API response:** Intentional for local dev before email delivery exists; remove raw `invite_token` from `POST /orgs/{org_id}/invitations` response in production.
- **Quota concurrency under extreme burst:** Current `check_and_consume` checks Postgres + Redis then increments Redis; tighten with a single Redis Lua reserve script if burst overages become a concern.
- **Default secrets:** `.env.example` uses local development secrets only; never reuse in staging/production.
- **Embedding dimensions fixed at `384`:** Matches `BAAI/bge-small-en-v1.5` / `all-MiniLM-L6-v2`. Switching models with another dimension requires an Alembic migration.
- **Heavy ML dependencies:** Phase 2 (`faster-whisper`, `pyannote.audio`, `torch`) should use a dedicated worker image target so the API image stays lean.

## Exact Inputs Phase 2 Needs

1. Audio storage backend choice (local Docker volume path vs MinIO/S3 env config)
2. Local Whisper model size default (e.g., `medium` or `small` for CPU) and `pyannote` Hugging Face token env var (`HF_TOKEN`)
3. Confirmation of embedding model and vector dimension (default assumed: `384`)
4. Initial labeled sample meeting audio + ground-truth transcript/items for Phase 2 smoke test & baseline WER/precision/recall/Cohen's kappa
5. Concrete LLM provider env values (`LLM_PROVIDER=ollama` with running Ollama model or hosted `openai` key)

## Ready-to-Paste Context Summary for Phase 2 Prompt

```text
MeetMind Phase 1 is complete in e:\MeetMind. It is a monorepo (backend/, web/, infra/, docs/, evals/) running locally via Docker Compose (postgres pgvector:pg16, redis 7-alpine, FastAPI backend, Celery worker) with Python 3.12, uv, ruff, mypy --strict, and pytest.

Database schema (Alembic 0001_initial_schema) already contains active Phase 1 tables (users, organizations, memberships, org_invitations, meetings, meeting_participants, meeting_permissions, audit_log with append-only DB trigger, org_quotas, org_usage, org_policies) AND reserved Phase 2-4 tables (transcripts, transcript_segments, action_items, decisions, open_questions, embeddings with vector(384) HNSW cosine index).

Auth uses Argon2id, 15-min HS256 JWT access tokens, and 7-day rotating refresh tokens with atomic Lua reuse detection and revocation in Redis DB 0. Authorization uses a single-source RBAC matrix (owner/admin/member/guest) layered with meeting permissions (owner/editor/viewer) exclusively via FastAPI dependencies (require_org_permission, require_meeting_permission) — never inline checks. Quotas use Redis hot counters flushed atomically via Lua to Postgres org_usage (HTTP 429 QUOTA_EXCEEDED). Celery uses Redis DB 2 (broker) and DB 3 (backend).

LLM access must go behind app/llm/interface.py (LLMProvider Protocol) configured via LLM_PROVIDER/LLM_BASE_URL/LLM_API_KEY/LLM_MODEL (supporting local ollama and hosted openai). Code style constraint: no comments or docstrings anywhere, clean self-explanatory names, small modules. Do not run git add/commit/push.

See docs/HANDOFF_PHASE_1.md, docs/DATA_MODEL.md, docs/ARCHITECTURE.md, docs/SECURITY.md, docs/ROADMAP.md, and docs/decisions/ADR-0001..0016 for full context. Now implement Phase 2 only.
```
