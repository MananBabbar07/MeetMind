# ADR-0005: Organization RBAC Model

- **Status:** Accepted
- **Context:** MeetMind is multi-tenant; organizations require predictable access boundaries for `owner`, `admin`, `member`, and `guest` roles without scattered conditional checks.
- **Options considered:**
  - *Static central role-to-permission matrix (`OrgRole` -> `frozenset[OrgPermission]`)* — Pros: single source of truth, trivial to audit and unit-test exhaustively, zero DB policy lookup overhead. Cons: custom org-defined roles require a schema extension later.
  - *Dynamic DB-backed RBAC tables* — Pros: arbitrary custom roles. Cons: premature complexity and harder reasoning for Phase 1.
  - *Inline `if role == "admin"` checks in routes* — Pros: fast to hack. Cons: error-prone, inconsistent, leaks authorization rules.
- **Decision:** Define `ORG_ROLE_PERMISSIONS` and `ORG_ROLE_RANK` in `app/authz/permissions.py`, enforce role hierarchy in `app/authz/policies.py`, and attach checks exclusively via `require_org_permission(...)` FastAPI dependencies.
- **Why:** Guarantees uniform authorization, protects the last owner from accidental lockout, and makes the matrix exhaustively testable.
- **Consequences:** Adding a new org permission requires updating the enum, matrix, unit tests, and `docs/SECURITY.md`.
- **Revisit-when:** Enterprise customers request custom user-defined roles or SCIM/SSO group mapping.
