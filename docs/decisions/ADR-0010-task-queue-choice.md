# ADR-0010: Background Task Queue Choice

- **Status:** Accepted
- **Context:** MeetMind needs reliable background execution for quota counter flushing (Phase 1) and long-running CPU-heavy transcription, diarization, agent extraction, and embedding jobs (Phases 2-4).
- **Options considered:**
  - *Celery with Redis broker/backend* — Pros: battle-tested Python standard, retries, beat scheduling, worker concurrency control, easy separate scaling for GPU/CPU queues. Cons: slightly verbose configuration and sync worker entrypoint needing `asyncio.run` for async DB helpers.
  - *ARQ / Taskiq (async-native)* — Pros: clean asyncio integration. Cons: smaller ecosystem and fewer battle-tested operational guides.
  - *FastAPI `BackgroundTasks`* — Pros: zero extra service. Cons: drops tasks on process restart and blocks API CPU/memory.
- **Decision:** Use Celery 5 with Redis DB `2` (broker) and DB `3` (result backend), with a dedicated `worker` Compose service and beat schedule configured for `flush_usage_counters`.
- **Why:** Boring, proven choice that matches the project specification and cleanly separates heavy STT/ML workloads from API request latency.
- **Consequences:** Async SQLAlchemy work inside Celery tasks wraps coroutines with `asyncio.run(...)` and disposes engines cleanly after execution. Phase 2 should add queue routing (`io`, `stt`, `llm`).
- **Revisit-when:** Job orchestration complexity justifies a workflow engine (e.g., Temporal or Prefect).
