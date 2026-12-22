# ADR-0007: Append-Only Audit Log Design

- **Status:** Accepted
- **Context:** Auth events, role changes, permission grants, policy/quota updates, and meeting accesses must be recorded immutably for accountability and compliance.
- **Options considered:**
  - *PostgreSQL `audit_log` table protected by a `BEFORE UPDATE OR DELETE` trigger* — Pros: transactional atomicity with business mutations, queryable by org/action/time, tamper resistance enforced at the DB level. Cons: large volume eventually requires partitioning/archival.
  - *Structured logs only (stdout)* — Pros: zero DB writes. Cons: hard for org admins to query via API and lacks transactional guarantees.
  - *External immutable log service (WORM/S3)* — Pros: strong external compliance posture. Cons: extra infra overhead for local-first Phase 1.
- **Decision:** Persist audit records in PostgreSQL `audit_log` with `created_at` only (no `updated_at`), `ON DELETE SET NULL` foreign keys, and trigger `trg_audit_log_append_only` rejecting `UPDATE` and `DELETE`. Failed logins and refresh-reuse detections commit explicitly before raising `401`.
- **Why:** Strong immutability guarantees with zero extra services and atomic consistency with domain writes.
- **Consequences:** Integration tests use `TRUNCATE` (which does not fire row-level delete triggers) for cleanup; production DB users should additionally drop `UPDATE`/`DELETE` grants on `audit_log`.
- **Revisit-when:** Audit volume grows into tens of millions of rows (add monthly range partitioning and cold archival).
