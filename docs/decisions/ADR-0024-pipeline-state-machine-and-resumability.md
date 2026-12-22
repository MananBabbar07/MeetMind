# ADR-0024: Pipeline State Machine and Resumability

- **Status:** Accepted
- **Context:** Batch processing has 8 sequential stages across I/O, ML, and LLM calls. Failures in later stages (e.g., temporary LLM outage) must not force re-running expensive STT/diarization.
- **Options considered:**
  - *Explicit meeting status state machine + `pipeline_jobs` & `pipeline_stage_runs` tables* — Pros: persisted valid transitions, full audit trail of every state change, exact per-stage duration/error/retry count, idempotent resume from last completed stage. Cons: two extra tables and strict transition validation.
  - *Fire-and-forget Celery chain updating a single text column* — Pros: minimal schema. Cons: hard to debug partial failures, impossible to resume cleanly, weak observability.
- **Decision:** Enforce valid meeting status transitions (`created` -> `uploaded` -> `transcribing` -> `diarizing` -> `analyzing` -> `reviewing` -> `awaiting_approval` -> `finalized`, plus `failed` and retry transitions back into active stages) in `app/pipeline/state_machine.py`. Track each execution in `pipeline_jobs` and each stage (`normalize`, `transcribe`, `diarize`, `guardrails`, `agents`, `reviewer`, `judge`, `awaiting_approval`) in `pipeline_stage_runs`. Retries skip already-completed stages unless `force=true`.
- **Why:** Guarantees idempotency, observability, and cost savings on transient failures.
- **Consequences:** Alembic migration `0002` updates `meetings.status` check constraint and adds `pipeline_jobs` + `pipeline_stage_runs`.
- **Revisit-when:** Pipeline requires branching DAG execution beyond linear stage progression.
