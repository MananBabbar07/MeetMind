# ADR-0002: Async SQLAlchemy 2 with asyncpg

- **Status:** Accepted
- **Context:** FastAPI serves concurrent REST requests and, in Phase 4, long-lived WebSocket audio streams; the data layer needs modern typing and non-blocking PostgreSQL I/O.
- **Options considered:**
  - *SQLAlchemy 2 async + `asyncpg`* — Pros: mature ORM, strict 2.0 `Mapped[]` typing, high-throughput async driver, native Alembic support. Cons: slightly more care with lazy loading and test event loops.
  - *Sync SQLAlchemy + threadpool* — Pros: simpler mental model. Cons: ties up worker threads during I/O spikes and WebSocket concurrency.
  - *SQLModel / Tortoise / raw asyncpg* — Pros: less boilerplate (SQLModel) or maximum speed (raw). Cons: weaker complex-schema maturity, less Alembic ergonomics, or manual query maintenance.
- **Decision:** Use SQLAlchemy 2.0 async with `asyncpg` and `expire_on_commit=False`.
- **Why:** Boring, proven choice that pairs cleanly with FastAPI, Alembic, pgvector, and `mypy --strict`.
- **Consequences:** Relationships are loaded explicitly via queries/joins (no implicit lazy I/O); tests use `NullPool` per function to avoid cross-loop connection reuse.
- **Revisit-when:** Profiling shows ORM overhead dominates a hot batch query (use SQLAlchemy Core expressions selectively first).
