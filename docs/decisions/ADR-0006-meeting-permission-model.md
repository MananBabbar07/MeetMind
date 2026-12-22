# ADR-0006: Meeting-Level Permission Model

- **Status:** Accepted
- **Context:** Sensitive meetings (executive reviews, HR, legal) should not be readable by every org member or guest by default, yet org owners/admins need oversight and creators need sharing controls.
- **Options considered:**
  - *Explicit `meeting_permissions` grants (`owner`, `editor`, `viewer`) layered on org roles* — Pros: least-privilege default for `member`/`guest`, clear creator ownership, straightforward SQL join filtering for RAG retrieval in Phase 3. Cons: admins must be trusted with org-wide oversight (mitigated via audit logging).
  - *Org-wide open access with private toggle* — Pros: fewer grant rows. Cons: accidental exposure of sensitive meetings when flag is missed.
  - *Full ACL/ReBAC graph engine (e.g. SpiceDB/OpenFGA)* — Pros: expressive arbitrary relations. Cons: heavy extra infrastructure unnecessary for two levels (`org` -> `meeting`).
- **Decision:** Layer `MeetingPermissionGrant` (`owner`, `editor`, `viewer`) on top of org roles. Org `owner`/`admin` inherit all meeting permissions via `meeting:admin_all` (every access is audit-logged). `member` and `guest` require explicit grants; meeting creators receive `owner`; `guest` cannot hold `owner`.
- **Why:** Delivers least-privilege security with minimal schema complexity and directly supports permission-aware pgvector filtering in Phase 3.
- **Consequences:** Every meeting read/write/delete/share uses `require_meeting_permission(...)`. Revoking or demoting the last meeting owner returns `409`.
- **Revisit-when:** Teams need group/department-level sharing or time-bounded external share links.
