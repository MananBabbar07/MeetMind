# ADR-0013: Testing Strategy

- **Status:** Accepted
- **Context:** Phase 1 enforces security-critical invariants (auth rotation/reuse, RBAC matrix, meeting permission layering, append-only DB trigger, Redis/Postgres quota flushing) that cannot be faithfully tested against fakes or SQLite.
- **Options considered:**
  - *Pure unit tests + real PostgreSQL (`pgvector`) & Redis integration tests via Compose/CI services* — Pros: verifies real migrations, JSONB defaults, PostgreSQL triggers, Lua scripts, and HTTP error contracts; fast (~seconds). Cons: requires Postgres and Redis running for integration suite.
  - *SQLite in-memory + fakeredis* — Pros: runs without services. Cons: misses `pgvector`, JSONB, `ON CONFLICT`, Lua scripting, and PostgreSQL trigger behavior.
  - *Testcontainers per pytest run* — Pros: self-contained on Docker hosts. Cons: slower startup inside Docker-in-Docker and nested Compose environments.
- **Decision:** Run `pytest` + `pytest-asyncio` + `httpx.AsyncClient(ASGITransport)` with unit tests for pure logic and integration tests against isolated `meetmind_test` Postgres DB and Redis DB `1` (provided by Compose locally and GitHub Actions `services:` in CI). Target 85%+ coverage (`--cov-fail-under=85` in CI).
- **Why:** Tests real infrastructure semantics while keeping execution fast and CI reliable.
- **Consequences:** `conftest.py` applies `alembic upgrade head` once per session and truncates tables between tests while keeping the `audit_log` append-only trigger active.
- **Revisit-when:** Test suite runtime grows significantly (split unit vs integration CI jobs or parallelize with `pytest-xdist`).
