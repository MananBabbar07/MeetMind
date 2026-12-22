# ADR-0001: Monorepo Layout

- **Status:** Accepted
- **Context:** MeetMind comprises a FastAPI backend, Celery worker, future web frontend, local infrastructure configs, evaluation suite, and extensive project documentation.
- **Options considered:**
  - *Monorepo (`backend/`, `web/`, `infra/`, `docs/`, `evals/`)* — Pros: single atomic history, shared Compose orchestration, unified CI, docs live beside code. Cons: slightly larger CI config as frontend grows.
  - *Polyrepo (separate backend, web, infra repos)* — Pros: independent release cadence. Cons: schema/API drift, duplicated Compose/CI setup, harder cross-phase handoffs.
- **Decision:** Use a single monorepo with `backend/`, `web/`, `infra/`, `docs/`, and `evals/`.
- **Why:** Small team velocity and reproducible Phase 1-4 handoffs strongly favor keeping contracts, migrations, docs, and Compose orchestration together.
- **Consequences:** CI uses job-level `working-directory` scoping (`backend/` now; `web/` and `evals/` added in Phases 3-4).
- **Revisit-when:** Separate teams require independent deployment permissions or CI duration exceeds 10 minutes even with path filtering.
