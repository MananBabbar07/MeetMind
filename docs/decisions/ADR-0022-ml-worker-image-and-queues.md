# ADR-0022: Separate worker-ml Image and Celery Queues

- **Status:** Accepted
- **Context:** Phase 2 introduces heavy ML dependencies (`torch`, `faster-whisper`, `pyannote.audio`, `presidio-analyzer`, `sentence-transformers`). Installing them into the FastAPI image balloons API builds and memory footprint.
- **Options considered:**
  - *Separate Dockerfile target `worker-ml` + Celery queues `default` and `ml` (`ml` concurrency 1)* — Pros: API and `default` worker stay tiny and fast to deploy/restart; ML worker scales independently and avoids OOM from parallel CPU Whisper/PyTorch jobs. Cons: two image targets to build in CI.
  - *Single monolithic image for API and workers* — Pros: one build target. Cons: multi-GB API container, slow rollouts, fragile dependency upgrades.
- **Decision:** Keep `base`/`runtime`/`dev` lean in `backend/Dockerfile` and add `worker-ml` installing optional `[ml]` dependencies plus `ffmpeg`. Route ML-heavy pipeline stages to Celery queue `ml` (`--concurrency=1`) and fast DB/quota/orchestration tasks to `default`.
- **Why:** Isolates memory pressure and keeps local/CI builds fast for non-ML work.
- **Consequences:** Default CI tests stub heavy ML adapters via Protocols so the core CI job stays fast; CI builds both `runtime` and `worker-ml` targets (or optional ML build job) to prevent Dockerfile drift.
- **Revisit-when:** GPU nodes allow higher concurrency or dedicated model-serving containers (Triton/vLLM).
