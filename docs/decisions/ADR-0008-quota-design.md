# ADR-0008: Quota and Usage Tracking Design

- **Status:** Accepted
- **Context:** Audio processing, storage, and LLM requests carry real cost; per-org limits must be enforced cheaply on every request without hot-row write contention in PostgreSQL.
- **Options considered:**
  - *Redis hot counters with atomic Lua drain flushed to PostgreSQL `org_usage`* — Pros: sub-millisecond increments, avoids hot Postgres row locks, durable daily rollups via `INSERT ... ON CONFLICT DO UPDATE`, clean Celery task integration. Cons: brief crash window if Redis loses unsaved writes (mitigated by Redis AOF persistence).
  - *Direct PostgreSQL row updates on every request* — Pros: zero lag between counters and DB. Cons: row lock contention under high concurrency.
  - *Redis-only counters without Postgres* — Pros: simplest code. Cons: loses billing/audit history across cache evictions or flushes.
- **Decision:** Store limits in `org_quotas`, increment daily Redis hashes (`usage:{org_id}:{YYYY-MM-DD}`) while marking `usage:dirty`, enforce `persisted + pending + delta <= limit` returning `429 QUOTA_EXCEEDED`, and flush atomically via Lua script into `org_usage` from Celery (plus a manual `POST /usage/flush` endpoint).
- **Why:** Combines fast runtime accounting with durable reporting and matches the exact Phase 1 requirement.
- **Consequences:** Celery Beat schedule is configured for 60s flushes; in Phase 4 concurrent burst enforcement can be tightened further by running the check-and-increment in a single Redis Lua script seeded from Postgres.
- **Revisit-when:** Billing requires strict financial metering with zero race window under extreme concurrency.
