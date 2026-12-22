# ADR-0029: Atomic Quota Reserve and Invite Token Environment Gating

- **Status:** Accepted
- **Context:** Phase 1 verification flagged two hardening items: raw `invite_token` was returned unconditionally in invitation responses (only safe for local dev without email delivery), and `QuotaService.check_and_consume` performed a non-atomic read-then-increment across Postgres and Redis.
- **Options considered:**
  - *Gate raw `invite_token` behind `settings.environment == "local"` and replace check-then-increment with a single atomic Redis Lua reserve script seeded from Postgres* — Pros: eliminates token leakage outside local dev, prevents concurrent burst requests from overshooting quotas. Cons: requires initializing Redis seed keys when missing (`quota_base:{org_id}:{metric}`).
  - *Leave both deferred to Phase 4* — Pros: zero Phase 1 edits. Cons: knowingly ships preventable security/race issues.
- **Decision:** Return `invite_token` only when `settings.environment == "local"`. Use a single atomic Redis Lua script (`_RESERVE_SCRIPT`) taking persisted Postgres totals as fallback seed (setting `quota_base` only if absent via `SETNX`), checking `base + pending + delta <= limit`, and incrementing all requested metrics atomically before returning `1` (allowed) or `{0, metric, used, limit}` (denied -> `429 QUOTA_EXCEEDED`).
- **Why:** Eliminates both race conditions and non-local token exposure cleanly before Phase 2 starts consuming meeting minutes.
- **Consequences:** When Redis flushes a bucket to Postgres, the flush script updates/resets pending deltas cleanly so `persisted + pending` stays accurate. Concurrency integration test verifies N parallel requests never exceed the limit.
- **Revisit-when:** Multi-region Redis clusters require distributed quota leasing.
