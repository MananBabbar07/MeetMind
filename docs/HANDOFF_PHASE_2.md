# Handover: Phase 2 -> Phase 3

## Final State

Phase 1 is verified and hardened, and Phase 2 (batch post-meeting pipeline) is implemented in `e:\MeetMind` with zero comments, zero docstrings, and zero `# type: ignore` pragmas. All changes remain unstaged in the working tree. No Phase 3 or Phase 4 work was started.

## How to Run Locally

```bash
make up
make migrate
make seed
make test
make eval
make demo
make lint
```

Optional ML worker (`ffmpeg`, `torch`, `faster-whisper`, `pyannote.audio`, `presidio`, `sentence-transformers`):

```bash
make up-ml
```

## What Is Done in Phase 2

- **Phase 1 verification & hardening:** `redis>=6.1.0` compatibility fix, SQLAlchemy lowercase enum `values_callable`, `@example.com` seed/test emails, `invite_token` gated to `ENVIRONMENT=local`, single atomic Redis Lua quota reserve script with concurrency test, `backend/uv.lock`, zero `# type: ignore` via `backend/typings/celery/__init__.pyi` and typed Redis helpers.
- **Storage & Infra:** `Storage` Protocol (`S3Storage` via MinIO + `LocalStorage`), magic-byte/extension/size validation (`wav`, `mp3`, `m4a`, `ogg`, `webm`, `mp4`), `worker-ml` Dockerfile target, Celery `default` & `ml` (`concurrency=1`) queues.
- **Schema (`0002_phase2_pipeline`):** `pipeline_jobs`, `pipeline_stage_runs`, `meeting_status_transitions`, `pii_mappings`, `item_revisions`, `human_labels`, `llm_usage`, plus verification/quarantine/sentiment/chunk metadata columns on existing tables.
- **Adapters:** `AudioNormalizer` (`ffmpeg` / WAV fallback), `Transcriber` (`faster-whisper` / stub), `Diarizer` (`pyannote.audio` 3.1 graceful fallback + max-overlap word alignment), `Embedder` (`BAAI/bge-small-en-v1.5` / `HashEmbedder`), `LLMProvider` (`OpenAICompatibleProvider`, `OllamaProvider`, `FakeLLMProvider`).
- **Guardrails:** `PIIRedactor` (`Presidio` / regex, `redact`/`mask`/`off`, reversible server-side vault), heuristic + optional LLM injection quarantine, `<untrusted_transcript>` blocks, strict timestamp citation validator.
- **Agents, Review & Judge:** Versioned prompts (`app/agents/prompts/*`), map-reduce `summarizer`, `action_item`, `decision`, `open_question`, `sentiment`, independent `reviewer`, independent `judge` (`JUDGE_LLM_*`), human approve/reject/edit/bulk-approve/finalize API, immutable finalized items with edit revisions & re-embedding on edit, Cohen's kappa API + CLI.
- **Evals & CI:** `evals/` harness (`jiwer` WER, embedding similarity + timestamp overlap F1, judge agreement), synthetic dataset, `evals/thresholds.json`, `make eval`, CI eval gate + optional ML jobs.
- **Docs & ADRs:** Updated `README.md`, `ARCHITECTURE.md`, `DATA_MODEL.md`, `API.md`, `SECURITY.md`, `ROADMAP.md`, `PROMPTS.md`, `EXECUTION_LOG.md`; added `PIPELINE.md`, `EVALS.md`, `HANDOFF_PHASE_2.md`, and `ADR-0017`..`ADR-0029`.

## What Is Deferred to Phases 3 & 4

- **Phase 3:** Permission-aware hybrid/vector RAG retrieval over `embeddings`, citation-grounded answer generation, voice Q&A (Whisper STT -> RAG -> LLM -> Piper TTS), text-only live Q&A mode, full `web/` frontend UI.
- **Phase 4:** Live WebSocket 16 kHz PCM pipeline, Silero VAD, rolling captions, OpenTelemetry + Langfuse, real-audio eval CI gating, load testing, production deployment manifests.

## Deviations & Open Risks

- **MinIO image registry:** `minio/minio:latest` and `quay.io/minio/minio:latest` were inaccessible without auth from this host; Compose uses `ghcr.io/coollabsio/minio:latest` (upstream MinIO mirror).
- **Compose `worker-ml` profile:** Kept under `profiles: ["ml"]` so default `make up` boots fast without pulling multi-GB PyTorch/CUDA layers; `make up-ml` builds and starts it on queue `ml`.
- **Synthetic eval dataset:** No real labeled audio was provided; default CI runs `FakeLLMProvider` + `HashEmbedder`. Drop real recordings into `evals/data/` using the format in `docs/EVALS.md`.
- **`pii_mappings` encryption at rest:** Scoped per `(org_id, meeting_id)` in Postgres; add envelope encryption with KMS in Phase 4 if compliance requires it.
- **Default local secrets:** `.env.example` holds local development credentials only.

## Exact Inputs Phase 3 Needs

1. Confirmation of frontend framework choice for `web/` (e.g., Next.js + TypeScript)
2. Piper TTS voice model selection and runtime container choice (API vs dedicated TTS container)
3. Real labeled meeting audio + transcripts if available to raise eval thresholds above synthetic baseline
4. RAG retrieval parameters (`top_k`, cosine distance cutoff, hybrid BM25 weighting preference)

## Ready-to-Paste Context Summary for Phase 3 Prompt

```text
MeetMind Phases 1 and 2 are complete in e:\MeetMind. Monorepo (backend/, web/, infra/, docs/, evals/) runs via Docker Compose (postgres pgvector:pg16, redis 7-alpine, minio S3 via ghcr.io/coollabsio/minio:latest, FastAPI backend, Celery worker on default queue, optional worker-ml profile on ml queue with concurrency 1).

Migrations 0001 and 0002 are applied. Active tables cover auth/RBAC/meeting permissions/audit_log (append-only trigger)/atomic Redis Lua quotas/org_policies plus pipeline_jobs, pipeline_stage_runs, meeting_status_transitions, pii_mappings (reversible server-side PII vault), transcripts, transcript_segments (with is_quarantined & sentiment), action_items/decisions/open_questions (with citations, reviewer verdict, judge sub-scores, revisions, is_finalized), item_revisions, human_labels, llm_usage, and embeddings (vector(384), HNSW cosine, start_ms, end_ms, speaker_label, org_id, meeting_id).

All Phase 2 outputs are embedded on finalization and re-embedded on edit via Embedder Protocol (BAAI/bge-small-en-v1.5 / HashEmbedder). LLM calls go exclusively behind app/llm/interface.py (FakeLLMProvider, OllamaProvider, OpenAICompatibleProvider). Authorization uses FastAPI dependencies only (require_org_permission, require_meeting_permission). Code style constraint: no comments, no docstrings, and no `# type: ignore` anywhere. Do not run git add/commit/push.

Read docs/HANDOFF_PHASE_2.md, docs/ARCHITECTURE.md, docs/DATA_MODEL.md, docs/PIPELINE.md, docs/EVALS.md, docs/API.md, docs/SECURITY.md, and ADR-0001..0029 before writing code. Now implement Phase 3 only.
```
