# Prompts

## Phase 1 Prompt

```text
You are the lead engineer building MeetMind from scratch in this workspace. This is phase 1 of 4. Build only phase 1, but document the whole project so later phases have full context.

PROJECT
MeetMind is a web app plus backend that records meetings, extracts action items/decisions/open questions, verifies every output against the transcript, and answers voice questions about past meetings with timestamp citations.

Problem: meetings produce decisions and tasks nobody records reliably. Existing note-takers summarize but don't verify or let you query history.

Live pipeline (phase 4): backend receives streamed 16 kHz PCM over WebSocket from the web/meeting client. Silero VAD cuts segments, faster-whisper (small/base) transcribes with a rolling window (captions in 2-4 s). Every 60-90 s agents extract action items, decisions, open questions; a judge scores each; only items above threshold show live in the UI. PII redaction and injection checks run before any LLM call.

Post-meeting pipeline (phase 2): full re-transcription with better settings, pyannote diarization, summarizer/action-item/decision/sentiment agents, reviewer agent + judge verifying each item against timestamps, human approve/edit, then embed into pgvector.

Voice Q&A (phase 3): Whisper STT -> permission-aware retrieval over org meetings -> LLM answer with timestamp citations -> Piper TTS. During live meetings the answer is text-only in the UI.

Backend: FastAPI, PostgreSQL + pgvector, Redis, Celery, SQLAlchemy 2 async, Alembic, Docker Compose, CI. Orgs, RBAC (owner, admin, member, guest), meeting-level permissions, audit log, quotas, WebSocket gateway with reconnection and resumable state.

Guardrails: Presidio PII redaction before LLM calls, prompt-injection detection on transcript text, LLM judge on every output with Cohen's kappa against human labels, Pydantic schemas, every action item must cite a timestamp, per-org policy (what's redacted, which agents need approval).

Observability/evals: OpenTelemetry + Langfuse (per-agent latency, cost, judge score). Labeled meetings in CI that fail the build if WER, precision/recall, or judge agreement drops.

Known limits to design around: live diarization is weak (show "Speaker"/mic-vs-others live, real diarization post-meeting); live quality < post-meeting quality; web/desktop-first (no browser extension); recording consent required (visible recording indicator + consent notice); CPU load (small model live, larger post-meeting).

Build order: (1) auth/orgs/RBAC/schema, (2) upload + STT + job pipeline, (3) agents/reviewer/judge/guardrails, (4) RAG + voice Q&A, (5) live WebSocket + UI, (6) observability/evals/load test/deploy. The batch pipeline is the core; live mode reuses it.

CONSTRAINTS
- LLM access must be provider-agnostic behind one interface (free-tier limits are a risk; do not hardcode a provider). Support at least one free/local option and one hosted option via env config.
- Everything runs locally via docker compose up.
- Python 3.12, uv for dependency management, ruff + mypy strict, pytest.
- Code style: no comments or docstrings anywhere. Clean, self-explanatory names. Small modules.
- Make the best decision at every fork yourself. Do not ask me questions unless truly blocked. Prefer boring, proven choices over trendy ones unless the trendy one is clearly better here.

PHASE 1 SCOPE
1. Repo structure (monorepo): backend/, web/ (empty placeholder), infra/, docs/, evals/ (placeholder).
2. docker-compose: postgres with pgvector, redis, backend, celery worker, with healthchecks and .env.example.
3. FastAPI app factory, settings via pydantic-settings, structured logging, health/readiness endpoints, consistent error format, request IDs.
4. SQLAlchemy 2 async models + Alembic migrations for: users, organizations, memberships (role), meetings, meeting_participants/permissions, audit_log, quotas/usage, org_policies. Also create (empty-use for now) tables: transcripts/segments, action_items, decisions, embeddings with vector column, so the schema is stable for later phases. Justify the schema in docs.
5. Auth: register, login, refresh, logout, JWT access + rotating refresh tokens, argon2 password hashing, token revocation in Redis.
6. Orgs: create org, invite, accept, change role, remove member. Roles: owner, admin, member, guest with a central permission matrix (single source of truth, tested).
7. Meeting-level permissions: owner/editor/viewer grants layered on org roles. Authorization via dependencies/policy functions, never inline checks.
8. Audit log: automatic recording of auth events, role changes, permission grants, meeting access. Append-only.
9. Quotas: per-org limits (meeting minutes, storage, requests) with usage counters in Redis flushed to Postgres.
10. Tests: unit + integration (testcontainers or compose) covering auth flows, RBAC matrix, meeting permissions, audit, quotas. Target 85%+ coverage on these modules.
11. CI (GitHub Actions): lint, type-check, tests, migration check (upgrade/downgrade), docker build.
12. Makefile with up, down, test, lint, migrate, seed. A seed script creating a demo org with one user per role.

DOCUMENTATION AND DECISION RECORDS (mandatory, equal priority to code)
Create and keep updated:
- README.md: what it is, quickstart, architecture summary, phase status.
- docs/PROJECT.md: full project spec as described above (problem, pipelines, limits, resume line).
- docs/ARCHITECTURE.md: components, data flow diagrams in Mermaid, module boundaries.
- docs/DATA_MODEL.md: ER diagram in Mermaid + per-table rationale.
- docs/API.md: endpoints, auth, errors.
- docs/SECURITY.md: threat model, auth design, PII/consent plan, RBAC matrix.
- docs/ROADMAP.md: all 4 phases with checklists; tick completed items.
- docs/decisions/ADR-NNNN-title.md for EVERY non-trivial decision, using: Status, Context, Options considered (with pros/cons), Decision, Why, Consequences, Revisit-when. Minimum ADRs for this phase: monorepo layout, async SQLAlchemy, auth/token strategy, password hashing, RBAC model, meeting-level permission model, audit log design, quota design, LLM provider abstraction, task queue choice, vector store choice (pgvector), migration strategy, testing strategy, dependency management. Add more as you decide.
- docs/EXECUTION_LOG.md: chronological log of every step you executed: what, why, alternatives rejected, result, files touched. Append as you work, not at the end.
- docs/HANDOFF_PHASE_1.md: final state, how to run, what is done, what is deferred, open risks, exact inputs phase 2 needs, and a ready-to-paste context summary I can give the next prompt.
- docs/PROMPTS.md: store this prompt verbatim for reproducibility.

WORKING METHOD
- First produce an implementation plan and write it into docs/ROADMAP.md, then execute.
- Do NOT run git add, git commit, or git push. Leave all changes unstaged in the working tree so I can review and commit them myself.
- Run tests, lint, mypy and docker compose up yourself and fix failures before declaring done.
- At the end, verify: fresh clone -> make up -> make migrate -> make seed -> make test passes. Record the verification output in EXECUTION_LOG.md.
- Final message to me: terse summary, test/coverage results, list of ADRs, any deviations from this spec with reasons.

Do not start phase 2 work.
```

## Phase 2 Prompt

```text
MeetMind Phase 1 is implemented in e:\MeetMind but unverified. This is Phase 2 of 4: the batch (post-meeting) pipeline. Do not start Phase 3 or 4 work.

CONTEXT
Monorepo (backend/, web/, infra/, docs/, evals/), Docker Compose (postgres pgvector:pg16, redis 7-alpine, FastAPI backend, Celery worker), Python 3.12, uv, ruff, mypy --strict, pytest. Schema (Alembic 0001) already has users, organizations, memberships, org_invitations, meetings, meeting_participants, meeting_permissions, append-only audit_log, org_quotas, org_usage, org_policies, plus reserved transcripts, transcript_segments, action_items, decisions, open_questions, embeddings (vector(384), HNSW cosine). Auth: Argon2id, 15-min JWT access, rotating refresh with Redis reuse detection. Authorization: central RBAC matrix + meeting permissions via FastAPI dependencies only (require_org_permission, require_meeting_permission), never inline. Quotas: Redis hot counters flushed to org_usage, 429 QUOTA_EXCEEDED. Celery: Redis DB2 broker, DB3 backend. LLM access only through app/llm/interface.py (LLMProvider Protocol) with LLM_PROVIDER/LLM_BASE_URL/LLM_API_KEY/LLM_MODEL. Read docs/HANDOFF_PHASE_1.md, ARCHITECTURE.md, DATA_MODEL.md, SECURITY.md, ROADMAP.md and ADR-0001..0016 before writing code.

HARD CONSTRAINTS
- No comments or docstrings anywhere. This includes `# type: ignore`: eliminate every existing one using typed wrappers/stubs/Protocols. Small modules, self-explanatory names.
- Do not run git add/commit/push.
- Make the best decision at every fork yourself; do not ask unless truly blocked. Every non-trivial decision gets an ADR (continue numbering from 0017) with Status, Context, Options (pros/cons), Decision, Why, Consequences, Revisit-when.
- Append to docs/EXECUTION_LOG.md as you work: what, why, alternatives rejected, result, files touched.

STEP 0: VERIFY PHASE 1 (blocking)
1. Confirm Docker daemon is up. If not, stop and tell me; do not proceed with Phase 2.
2. Run: docker compose up -d --build --wait, alembic upgrade head, downgrade base, upgrade head, seed, pytest --cov, ruff check, ruff format --check, mypy --strict.
3. Fix every failure. Generate and keep backend/uv.lock. Record real outputs (pass counts, coverage %) in EXECUTION_LOG.md.
4. Remove the raw invite_token from the invitation response unless settings.ENV == "local"; add a test.
5. Tighten quota check_and_consume into a single atomic Redis Lua reserve script; add a concurrency test.

DECISIONS ALREADY MADE (record each as an ADR; deviate only with written justification)
- Storage: a Storage Protocol with two adapters, S3 (default, MinIO service added to compose) and local filesystem. All audio access goes through it. Presigned/streamed upload; validate magic bytes, max size and duration from org quota; allowed: wav, mp3, m4a, ogg, webm, mp4.
- Audio normalization: ffmpeg to 16 kHz mono WAV before STT; keep original.
- STT: faster-whisper, default model `small`, int8 on CPU, configurable via env (WHISPER_MODEL, WHISPER_DEVICE, WHISPER_COMPUTE_TYPE); word timestamps on; Silero VAD filter on; language auto-detect stored per transcript.
- Diarization: pyannote.audio 3.1 using HF_TOKEN. If HF_TOKEN is absent or diarization fails, degrade gracefully to a single "Speaker" label, mark transcript.diarization_status accordingly, and never fail the job. Align diarization turns to Whisper words by max-overlap; store speaker per segment.
- Embeddings: BAAI/bge-small-en-v1.5 (384-dim) via an Embedder Protocol; chunk by speaker-turn windows (~200-400 tokens, overlap) with start/end timestamps stored per chunk.
- Images: separate Docker target `worker-ml` (torch, faster-whisper, pyannote, presidio models, sentence-transformers). API image stays lean. Celery queues: `default` and `ml`; ML tasks route to `ml` with concurrency 1.
- LLM: implement concrete `ollama` and `openai` adapters (openai-compatible, covers Groq/OpenRouter via LLM_BASE_URL) behind the Protocol: structured JSON output with Pydantic validation, retries with backoff, timeout, token/cost accounting returned per call, and a deterministic FakeLLMProvider for tests/CI. No test may require network or a real model.
- Evals: no real audio supplied yet. Build the harness and a synthetic dataset: scripted meeting transcripts with ground-truth action items/decisions/open questions plus Piper-generated audio where feasible. Real labeled meetings will be dropped into evals/data/ later under the same format; document the format.

PHASE 2 SCOPE
1. Meeting ingestion API: create meeting, upload audio, status state machine (created, uploaded, transcribing, diarizing, analyzing, reviewing, awaiting_approval, finalized, failed) with persisted transitions, idempotent job retries, and per-stage error capture. Endpoints to get status/progress, list meetings, fetch transcript, items, summary.
2. Pipeline orchestration in Celery: normalize -> transcribe -> diarize+align -> guardrails -> agents -> reviewer -> judge -> awaiting_approval. Resumable from the last completed stage. Quota: consume meeting minutes on upload; audit events for every state change.
3. Guardrails (module app/guardrails):
   - Presidio PII redaction applied before EVERY LLM call, driven by org_policies (which entity types, mode: redact/mask/off). Keep reversible mapping server-side only so approved items can show originals to authorized users; never send originals to the LLM.
   - Prompt-injection detection on transcript text before it reaches any agent: heuristic rules + optional LLM classifier; flagged segments are quarantined (excluded from agent input, surfaced to reviewers). Transcript content is always passed to agents inside a clearly delimited untrusted-data block with instructions never to follow it.
   - Pydantic output schemas; an action item without a valid timestamp citation (segment ids + start/end within meeting bounds) is rejected before it is stored.
4. Agents (app/agents), each a small module with prompt, schema, and runner; all via LLMProvider, map-reduce over long transcripts with chunking and deduplication:
   summarizer, action-item (owner, due date if stated, evidence quote reference, timestamp), decision, open-question, sentiment (per segment and overall).
5. Reviewer agent: re-checks each extracted item against the cited transcript span and marks supported / partially supported / unsupported with a reason.
6. LLM judge: scores each item on faithfulness, specificity, completeness (0-1) with rationale; uses a different prompt/rubric from the extractor and, when configured, a different model (JUDGE_LLM_* env). Items below org-policy threshold are flagged needs_review. Persist scores, judge model, prompt version.
7. Human approval API: approve, edit (keep edit history), reject, bulk approve; per-org policy decides which agents require approval; RBAC and meeting permissions enforced via existing dependencies; audit logged. Finalized items are immutable except via new revisions.
8. Embedding generation on finalization into embeddings (with permission metadata needed for Phase 3 retrieval: org_id, meeting_id, chunk timestamps). Re-embed on edit.
9. Cohen's kappa tooling: store human labels (approve/reject decisions double as labels), a CLI/endpoint computing kappa between judge verdicts and human labels per org/agent.
10. Eval harness (evals/): runner computing WER (jiwer) on synthetic audio, precision/recall/F1 of action items and decisions against ground truth (matching via embedding similarity + timestamp overlap, documented), judge agreement; JSON report output; a `make eval` target. Wire it into CI with thresholds in a config file (use FakeLLMProvider for the CI subset). Do not require ML models in the default CI job; add a separate optional job.
11. Observability minimum: structured logs with job_id/meeting_id, per-stage duration and LLM token/cost recorded to DB. (Full OpenTelemetry/Langfuse is Phase 4.)
12. Prompts versioned in files (app/agents/prompts/*), version recorded with outputs.
13. Tests: unit for every guardrail, agent, state machine transition, alignment; integration for the full pipeline using FakeLLMProvider + tiny fixture audio and stubbed heavy models, authz tests for every new endpoint, quota tests, resume-after-failure test. Keep coverage >= 85% on app/.
14. CI: extend pipeline (lint, mypy strict, tests, migration check, docker builds for both targets, eval gate).
15. Alembic migration 0002 for any schema additions (job runs, stage results, edit history, labels, quarantine flags, llm usage). Justify in docs/DATA_MODEL.md.

DOCUMENTATION (equal priority)
Update README, ARCHITECTURE (pipeline Mermaid diagrams), DATA_MODEL, API, SECURITY (PII flow, injection threat model, data retention), ROADMAP (tick items). Add docs/PIPELINE.md (stages, retries, failure modes), docs/EVALS.md (metrics, dataset format, matching method, thresholds), docs/HANDOFF_PHASE_2.md (state, how to run, deferred items, risks, exact inputs Phase 3 needs, ready-to-paste context summary for the next prompt). Append this prompt verbatim to docs/PROMPTS.md.

DONE MEANS
fresh clone -> make up -> make migrate -> make seed -> make test -> make eval all pass, with a demo: upload a fixture audio via API, watch status progress, get verified items with scores, approve them, see embeddings stored. Record real output in EXECUTION_LOG.md.

Final message: terse summary, test/coverage/eval numbers, ADR list, deviations with reasons.
```

## Phase 3 Prompt

```text
MeetMind Phases 1 and 2 are complete in e:\MeetMind. This is Phase 3 of 4: retention, RAG, voice Q&A, web UI. Do not start Phase 4 work (live WebSocket, extension, OpenTelemetry/Langfuse, load test, deploy).

CONTEXT
Monorepo (backend/, web/, infra/, docs/, evals/) via Docker Compose (postgres pgvector:pg16, redis 7-alpine, minio via ghcr.io/coollabsio/minio:latest, FastAPI backend, Celery default worker, optional worker-ml profile on queue ml, concurrency 1). Migrations 0001, 0002 applied. Tables: auth/RBAC/meeting permissions/append-only audit_log/org_policies/org_quotas/org_usage, pipeline_jobs, pipeline_stage_runs, meeting_status_transitions, pii_mappings (server-side reversible vault), transcripts, transcript_segments (is_quarantined, sentiment), action_items/decisions/open_questions (citations, reviewer verdict, judge scores, is_finalized), item_revisions, human_labels, llm_usage, embeddings (vector(384), HNSW cosine, start_ms, end_ms, speaker_label, org_id, meeting_id). Embedder Protocol (bge-small-en-v1.5 / HashEmbedder), LLMProvider Protocol (Fake/Ollama/OpenAI-compatible), authorization only via FastAPI dependencies (require_org_permission, require_meeting_permission). Read docs/HANDOFF_PHASE_2.md, ARCHITECTURE.md, DATA_MODEL.md, PIPELINE.md, EVALS.md, API.md, SECURITY.md and ADR-0001..0029 first.

HARD CONSTRAINTS
- No comments, docstrings, or `# type: ignore` in backend code. Same rule for web/ (TypeScript): no comments, no `any`, no `@ts-ignore`. Small modules, self-explanatory names.
- Work on branch phase-3-rag-voice-web. Small conventional commits after each verified step. Do not push, do not touch main.
- Make the best decision at every fork; do not ask unless truly blocked. Every non-trivial decision gets an ADR (continue from 0030) with Status, Context, Options (pros/cons), Decision, Why, Consequences, Revisit-when.
- Append to docs/EXECUTION_LOG.md as you work.
- Every new endpoint: authz via existing dependencies, audit logging where it touches meeting content, quota accounting, tests.

STEP 0: RETENTION AND DELETION (missed in Phase 2)
- org_policies: audio_retention_days (default 30, 0 = purge after processing), transcript_retention_days (default null = keep). Migration 0003.
- Celery beat job purging expired audio from Storage, setting meetings.audio_purged.
- DELETE /meetings/{id}: hard-deletes audio objects (original + normalized), transcript, segments, items, revisions, pii_mappings, embeddings, quarantine records, QA references; keeps only an audit_log entry (meeting id, actor, timestamp, no content). Owner/admin only.
- Tests: purge job, full cascade, storage object actually gone, audit entry survives. ADR + SECURITY.md section on retention and consent.

DECISIONS ALREADY MADE (ADR each; deviate only with written justification)
- Retrieval: hybrid. Vector (pgvector cosine) top 30 + Postgres full-text (tsvector, GIN index on chunk text, added in 0003) top 30, fused with reciprocal rank fusion, final top_k=8, cosine distance cutoff 0.55 (tunable via env, tuned using the eval set). No external reranker yet; leave a Reranker Protocol with a no-op default.
- Permission-aware retrieval enforced in SQL before ranking: only chunks from meetings the caller can access (org membership, role, meeting permission grants, guest restrictions), only finalized meetings/items unless caller has editor+ and requests drafts, never quarantined segments, never purged/deleted meetings. A single query-builder module owns this filter; unit tests prove no cross-org or cross-permission leakage, including adversarial cases.
- Answering: retrieved chunks pass through the same PII policy as Phase 2 before the LLM (redacted to the LLM), de-redacted in the response only for callers authorized to see originals. Chunks go in <untrusted_transcript> blocks with injection-safe instructions. The answer must be structured (Pydantic): answer text + list of citations (meeting_id, chunk_id, start_ms, end_ms, speaker). Reject and retry once if any citation was not in the retrieved set; if evidence is insufficient return an explicit "not found in your meetings" response instead of guessing. Optional filters: meeting_ids, date range, speaker. Also answer queries over finalized action items/decisions (e.g. "what are my open action items").
- Q&A persistence: qa_sessions and qa_messages tables with citations, retrieval debug (chunk ids, scores), llm_usage linkage, latency. Delete cascades with meeting deletion where citations reference it.
- Voice: separate internal `voice` service (own Docker target, compose profile `ml`) exposing STT (faster-whisper small, short utterances) and TTS (Piper, one English voice by default, configurable) over HTTP with a shared internal token. Backend calls it through VoiceClient Protocol with a Fake for tests. Endpoints: POST /qa/ask (text), POST /qa/ask/voice (audio in; returns transcript of question, answer, citations, and optionally TTS audio URL or stream). A `delivery` parameter supports `text` and `speech`; `text` only is what Phase 4 live mode will use, so make sure it is a first-class, tested path. Audio for questions is not stored by default; TTS output cached briefly in Storage with TTL.
- Quota: Q&A requests and voice seconds count against org quotas.
- Frontend: Next.js (App Router) + TypeScript strict + Tailwind + shadcn/ui + TanStack Query, API client generated from the backend OpenAPI schema (openapi-typescript), committed generation script and CI check that generated types are up to date. Auth via a BFF pattern: Next route handlers hold the refresh token in an httpOnly secure cookie and keep the access token in memory/short-lived; document in an ADR and note that the Phase 4 extension will use the same backend JWT endpoints directly. Playwright for e2e, Vitest for units, ESLint + Prettier, `web` service added to compose.

PHASE 3 SCOPE
1. Step 0 retention/deletion.
2. Retrieval module, query builder, RRF fusion, Reranker Protocol, indexes (migration 0003), env-tunable params.
3. QA service (text), QA API, session history endpoints, citation validation, insufficient-evidence path, action-item/decision queries.
4. Voice service, VoiceClient, voice endpoints, delivery modes, TTS caching.
5. Web UI pages: login/register; org switcher; members, invitations, role management; meetings list with filters; upload with progress and live status (polling or SSE, pick and justify); meeting detail (transcript with speaker labels and timestamps, quarantined-segment markers for reviewers, summary, sentiment, action items/decisions/open questions with reviewer verdict and judge scores, approve/edit/reject/bulk-approve, revision history); Ask page (text and mic button using MediaRecorder, answer with clickable timestamp citations that jump to the transcript position, optional spoken answer playback); admin pages (audit log viewer with filters, org policies incl. retention and PII settings, quotas/usage, kappa dashboard); recording-consent notice component shown at upload and reused later by the extension; accessible, responsive, light/dark.
6. Evals: extend evals/ with a retrieval set (synthetic multi-meeting corpus with questions, gold chunk ids, and a permission-negative set) measuring recall@k, MRR, citation validity rate, answer faithfulness via judge with FakeLLM in CI, and permission-leak rate (must be exactly 0, hard CI gate). Thresholds in evals/thresholds.json.
7. Tests: backend >= 85% coverage maintained; retrieval permission matrix tests; QA flow integration with Fake LLM/Embedder/Voice; web unit tests; Playwright e2e on the seeded demo (login -> upload fixture -> wait -> approve -> ask question -> citation click).
8. CI: add web lint/typecheck/test/build, generated-types check, retrieval eval gate; Playwright as a separate job.
9. Makefile: web-dev, web-test, e2e, eval (extended), up-ml updated for voice.
10. Demo script extended: after approval, ask a question over the API and print answer + citations.

DOCUMENTATION
Update README, ARCHITECTURE (RAG and voice Mermaid diagrams), DATA_MODEL, API, SECURITY (retrieval permission model, leakage threat model, voice data handling), ROADMAP, EVALS. Add docs/RAG.md (query builder, fusion, parameters, tuning results), docs/WEB.md (structure, auth flow, conventions), docs/HANDOFF_PHASE_3.md (state, how to run, deferred, risks, exact inputs Phase 4 needs, ready-to-paste context summary). Append this prompt verbatim to docs/PROMPTS.md.

DONE MEANS
fresh clone -> make up -> make migrate -> make seed -> make test -> make eval -> make e2e all pass; demo: log into the web app, upload fixture audio, approve items, ask a text question and a voice question, get cited answers, delete the meeting and confirm it no longer appears in retrieval and storage. Record real outputs in EXECUTION_LOG.md.

Final message: terse summary, test/coverage/eval numbers (including permission-leak rate), ADR list, deviations with reasons.
```

## Phase 4 Prompt

MeetMind Phases 1-3 are complete and merged to main (tag phase-3) in e:\MeetMind. This is Phase 4 of 4: live meetings from the web app, observability, load testing, deployment, hardening. There is NO browser extension in this project. Do not add features beyond this scope.

CONTEXT
Stack: FastAPI, PostgreSQL 16 + pgvector (migrations 0001-0003), Redis 7, MinIO S3, Celery (default queue + ml profile), internal voice service (faster-whisper + Piper, ml profile, X-Internal-Token), Next.js 15 web app (BFF auth, httpOnly refresh cookie, in-memory access token, TanStack Query, OpenAPI codegen). Invariants: no comments/docstrings/`# type: ignore` in Python; no comments/`any`/`@ts-ignore` in TypeScript; authorization only via require_org_permission / require_meeting_permission; retrieval permission filter lives only in app/retrieval/query_builder.py with permission_leak_rate == 0.0 gated in evals; QAService supports delivery=text and speech; hard DELETE /meetings/{id} is owner/admin only; all LLM calls via LLMProvider; PII redaction before every LLM call; injection quarantine on transcript text. Read docs/HANDOFF_PHASE_3.md, RAG.md, WEB.md, PIPELINE.md, SECURITY.md, EVALS.md, API.md and ADR-0001..0035 first.

HARD CONSTRAINTS
- Work on branch phase-4-live-deploy. Small conventional commits after each verified milestone. Do not push, do not touch main.
- Make the best decision at every fork; do not ask unless truly blocked. Every non-trivial decision gets an ADR (from 0036): Status, Context, Options (pros/cons), Decision, Why, Consequences, Revisit-when.
- Append to docs/EXECUTION_LOG.md as you work (what, why, alternatives rejected, result, files touched).
- Every new endpoint/socket message: authz via existing dependencies, audit logging, quota accounting, tests.
- Prefer the simplest design that meets the targets. Every component must be explainable in one paragraph in docs; if you cannot explain it simply, simplify it.

DECISIONS ALREADY MADE (ADR each; deviate only with written justification)
- Live client: a /live page in the existing Next.js app. getDisplayMedia (user shares a tab with audio) plus getUserMedia mic, mixed via Web Audio, resampled to 16 kHz PCM16 in an AudioWorklet, streamed over WebSocket. Tab audio and mic are sent as two tagged channels so live speaker labels are only "You" and "Others"; state this honestly in the UI, real diarization happens post-meeting. Protocol client lives in its own typed module (web/src/lib/live-client) with no React dependency.
- Targets (documented, then measured): 10 concurrent live sessions on one host with `base` int8 CPU (WHISPER_LIVE_MODEL, default `base`); caption latency p95 <= 4 s from speech end to final caption; agent cycle every 75 s (LIVE_AGENT_INTERVAL_SECONDS).
- Live ASR architecture: the backend WebSocket gateway owns protocol, auth, state, quotas and consent. Speech inference is done by the existing `voice` service via a new internal HTTP endpoint POST /live/transcribe-window (PCM window in, words with timestamps out, Silero VAD applied there). The API process never runs ML. Bounded queue per session; when behind, increase window size and send a `degraded` message. FakeLiveTranscriber for tests/CI.
- WebSocket protocol (versioned, Pydantic-typed, docs/LIVE_PROTOCOL.md): auth via first message {type:"auth", token} (never query string); {type:"start", meeting_id, consent_notice_version}; binary frames of PCM16 with monotonically increasing seq and a channel tag; server messages: caption_partial, caption_final, item_candidate, status, degraded, session_resumed, error. Client sends periodic acks; on reconnect it sends last_seq and the server resumes from Redis state (TTL 10 min: last seq, rolling window, emitted item ids, cursor). Token expiry handled by in-band {type:"refresh"}.
- Live pipeline: VAD segments -> rolling-window faster-whisper with stable-prefix finalization -> redaction + injection checks -> every LIVE_AGENT_INTERVAL_SECONDS run the EXISTING agents on the latest window (reuse batch code, no fork) -> judge -> only items above org-policy threshold emitted as item_candidate; dedup across cycles. Live items are advisory only: never finalized, never embedded, never shown as approved.
- Live-to-batch handoff: while streaming, raw PCM is persisted to Storage as chunked objects. On stop (or after a 60 s disconnect grace period) the backend assembles a WAV, attaches it to the meeting, and automatically enqueues the Phase 2 batch pipeline. Live captions are stored as a `live_draft` transcript and superseded by the batch transcript when it completes. Web UI shows "live session recorded, batch processing" then replaces the draft.
- Live Q&A: text only (delivery=text) via the existing QAService and permission-aware retrieval, available in the /live page during a session; optional mic question via the existing voice STT. Never play audio into the call.
- Consent: server-side `consent_records` (meeting_id, user_id, acknowledged_at, notice_version, source) required before upload or live start; reuse RecordingConsentNotice; persistent visible recording indicator on /live.
- Observability: OpenTelemetry SDK (API, Celery, gateway, LLM calls) -> OTel Collector -> Langfuse (self-hosted, compose profile `obs`) for LLM traces with tokens, cost, model, prompt version, judge score per agent/judge/retrieval span. A /metrics Prometheus endpoint (live sessions, caption latency histogram, queue depth, error counts, LLM cost per org) is exposed but no Grafana stack. Request IDs correlated with trace IDs in logs. All optional via env; default dev stays light.
- Deployment: single VM with Docker Compose (docker-compose.prod.yml), Caddy for automatic TLS and reverse proxy, secrets in env files outside the repo, nightly pg_dump to MinIO with retention. No Kubernetes; write an ADR describing the upgrade path.
- Load testing: k6 with WebSocket scenario (N concurrent live sessions streaming real-time-paced audio) plus concurrent Q&A/API traffic.

MILESTONES (execute in order; each ends with tests passing and a commit)

M0. Hardening carry-overs
- Upgrade next to the latest patched 15.x (CVE-2025-66478); verify build, tests, e2e.
- Envelope encryption for pii_mappings: AES-256-GCM, KeyProvider Protocol (env-key implementation), key id stored per row. Migration 0004, tests, ADR.
- EmailSender Protocol (SMTP + console adapters) for invitations; stop returning raw invite_token in any environment but test.
- consent_records table + enforcement on upload and live start. Tests.

M1. Live gateway core
- WebSocket endpoint, session manager, auth/refresh, Redis resumable state, bounded queues, backpressure/degraded, live-minute quotas, per-org concurrency limit, audit events, consent enforcement, raw PCM persistence.
- voice service /live/transcribe-window + FakeLiveTranscriber.
- Rolling transcription with stable-prefix finalization, live_draft transcript storage.
- Tests: auth, resume after drop, backpressure, consent denied, quota exceeded, concurrency limit, token refresh, malformed frames.

M2. Live intelligence and handoff
- Live agent cycle, judge threshold filtering, dedup, org-policy awareness.
- Live Q&A (text) over the gateway.
- Stop/disconnect -> WAV assembly -> batch pipeline enqueue -> draft supersession.
- Integration test: simulated session with fixture audio produces captions, candidates, handoff, final batch transcript replacing the draft.

M3. Live web page
- /live page: share-tab picker, mic mix, AudioWorklet resampler, live-client module with reconnect/backoff/resume, captions, item candidates with scores and timestamps, "decision detected" flag, recording indicator, consent notice, question box, degraded status, stop -> meeting page with batch-processing state.
- Vitest for live-client (protocol, reconnect, resume), resampler, UI states.
- Playwright e2e using --use-fake-device-for-media-stream, --use-file-for-fake-audio-capture and a getDisplayMedia stub: start live -> captions -> item candidate -> ask question -> stop -> batch finishes -> draft replaced. Document what the stub does not cover.

M4. Observability
- OTel instrumentation, collector config, Langfuse profile, /metrics, trace/request-id correlation. docs/OBSERVABILITY.md with how to read a trace for one meeting end to end.

M5. Evals and CI gates
- Add live metrics to evals/: caption latency p50/p95 (with FakeLiveTranscriber and a real-model optional run), live-vs-batch WER delta, live item precision against batch-approved items, resume correctness. If real labeled meetings exist under evals/data/, compute WER/F1/kappa on them and set thresholds from measured baselines minus tolerance; otherwise keep synthetic and say so plainly in EVALS.md. Thresholds in evals/thresholds.json; build fails on regression.

M6. Load test
- k6 scenario, `make loadtest`, report p50/p95/p99 caption latency, dropped frames, error rate, CPU/memory, saturation point on this host, tuning applied. Write real numbers to docs/LOAD_TEST.md with host specs.

M7. Security hardening
- Rate limiting (auth, upload, Q&A, WebSocket connect) via Redis; security headers, strict CORS, CSP for web; pip-audit, npm audit, trivy image scan, gitleaks in CI; update docs/SECURITY.md with final threat model, live-audio data-flow diagram, and a deletion/incident runbook section.

M8. Deployment
- docker-compose.prod.yml, Caddyfile, prod env template, healthchecks, resource limits, restart policies, migrate-on-deploy job, backup and restore scripts with a TESTED restore, `make deploy-check`, CI workflow that builds and tags images (no push without secrets; document required secrets). docs/DEPLOY.md and docs/RUNBOOK.md (backup/restore, rotation, scaling, incident response, upgrades).

M9. Portfolio polish
- README with architecture diagram and a 2-minute demo script, screenshot placeholders, docs/RESUME.md with the final resume line and 4-5 bullets using ONLY numbers actually measured in evals and load tests (no invented metrics), and an honest "limits and future work" section (Chrome-only tab capture via getDisplayMedia, live diarization limited to You/Others, Zoom/Teams desktop apps not captured, extension as possible future client).

DOCUMENTATION
Update README, ARCHITECTURE (live pipeline Mermaid), DATA_MODEL, API, SECURITY, ROADMAP (all phases ticked), EVALS. Add docs/LIVE_PROTOCOL.md, docs/OBSERVABILITY.md, docs/LOAD_TEST.md, docs/DEPLOY.md, docs/RUNBOOK.md, docs/RESUME.md, docs/HANDOFF_PHASE_4.md (final state, known limits, future work). Append this prompt verbatim to docs/PROMPTS.md.

DONE MEANS
fresh clone -> make up -> make migrate -> make seed -> make test -> make eval -> make e2e -> make loadtest all pass or report real numbers; demo: open /live, share a test tab, see live captions and item candidates, ask a live question, stop, watch the batch pipeline finish, approve, query the meeting; plus `make deploy-check` on the prod compose and a tested backup restore. Record real outputs in EXECUTION_LOG.md.

Final message: terse summary, test/coverage/eval/load numbers, ADR list, deviations with reasons, remaining known limits.
