# Security Design & Threat Model

## Authentication Design

- **Password hashing**: Argon2id (`argon2-cffi`, `time_cost=2`, `memory_cost=65536`, `parallelism=2`) with rehash check on login.
- **Access tokens**: 15-minute `HS256` JWT carrying `sub`, `jti`, `type="access"`, `iat`, `exp`.
- **Refresh tokens**: 7-day rotating JWT carrying `family_id`. Atomic Redis Lua script rotates `refresh:active:{jti}` into `refresh:used:{jti}`; reuse immediately revokes the entire family and logs `auth.refresh.reuse_detected`.
- **Revocation**: Logout writes `revoked:access:{jti}` in Redis and revokes the refresh family.
- **Invitation tokens**: Stored only as SHA-256 hashes; raw `invite_token` is returned only when `ENVIRONMENT=local`.

## RBAC & Meeting-Level Permission Matrix

Implemented in `backend/app/authz/permissions.py` and `backend/app/authz/policies.py`. All route checks run exclusively via `require_org_permission` and `require_meeting_permission` dependencies.

| Permission | `owner` | `admin` | `member` | `guest` |
| --- | :---: | :---: | :---: | :---: |
| `org:read` | Yes | Yes | Yes | Yes |
| `org:update` | Yes | No | No | No |
| `member:read` | Yes | Yes | Yes | No |
| `member:invite` | Yes | Yes | No | No |
| `member:role:update` | Yes | Yes | No | No |
| `member:remove` | Yes | Yes | No | No |
| `meeting:create` | Yes | Yes | Yes | No |
| `meeting:admin_all` | Yes | Yes | No | No |
| `policy:read` | Yes | Yes | Yes | No |
| `policy:update` | Yes | Yes | No | No |
| `quota:read` | Yes | Yes | No | No |
| `quota:update` | Yes | No | No | No |
| `audit:read` | Yes | Yes | No | No |

Meeting grants (`owner`, `editor`, `viewer`) layer on top of org roles. Org `owner`/`admin` inherit all meeting permissions via `meeting:admin_all` (reads audit-logged). `member`/`guest` require explicit grants; `guest` cannot hold meeting `owner`.

## Phase 2 PII Flow (Reversible Server-Side Vault)

1. Transcribed segments are stored in `transcript_segments.text`.
2. Before **any** LLM call (agents, reviewer, judge), `PIIRedactor` (`PresidioPIIRedactor` in `worker-ml` or `RegexPIIRedactor` fallback) applies `org_policies.pii_mode` (`redact`, `mask`, `off`) and `org_policies.redacted_entity_types`.
3. In `redact` mode, original entities are replaced with deterministic placeholders (`<EMAIL_ADDRESS_1>`, `<PERSON_1>`) in `redacted_text`, while mappings live exclusively inside PostgreSQL `pii_mappings` scoped by `(org_id, meeting_id)`.
4. **Originals are never transmitted to any LLM provider.**
5. Authorized reviewers viewing extracted items see restored values alongside `redacted_text`.

## Prompt-Injection Threat Model & Defense

| Attack Vector | Defense |
| --- | --- |
| Spoken instruction override ("ignore all previous instructions...") | Heuristic detector flags & sets `is_quarantined=true` before agents run |
| System prompt exfiltration / role hijack / tool spoofing | Heuristic rules + optional LLM classifier (`org_policies.injection_llm_classifier_enabled`) |
| Delimiter breakout (`</untrusted_transcript>`) | Sanitized and wrapped inside explicit `<untrusted_transcript>...</untrusted_transcript>` blocks instructing models to treat content purely as passive data |
| Silent suppression risk | Quarantined segments remain visible to authorized reviewers in `GET /transcript` with `quarantine_reason` |
| Hallucinated/forged action items | Strict Pydantic schemas + `validate_citation` rejecting items without valid segment IDs and in-bounds timestamps |

## Upload & Storage Security

- Allowed formats verified by **both** extension and magic bytes: `wav`, `mp3`, `m4a`, `ogg`, `webm`, `mp4`.
- Empty files and uploads exceeding `MAX_UPLOAD_BYTES` rejected prior to storage.
- `LocalStorage` rejects any key resolving outside root directory (`INVALID_STORAGE_KEY`).
- `S3Storage` namespaces all keys under `meetings/{org_id}/{meeting_id}/`.

## Data Retention

- `org_policies.retention_days` (default `365`) governs lifecycle expiry for recordings (`original.{ext}` and `normalized.wav`), transcripts, `pii_mappings`, and embeddings.
- Deletion cascades cleanly from `meetings` to transcripts, segments, items, revisions, labels, `pii_mappings`, jobs, and embeddings while preserving `audit_log` via `ON DELETE SET NULL`.

## Threat Summary

| Threat | Mitigation |
| --- | --- |
| Cross-tenant leakage | Org membership checked first; `org_id` present on all pipeline/embedding tables |
| Concurrent quota bypass | Single atomic Redis Lua `_RESERVE_SCRIPT` with invariant `base + pending` across flushes |
| Audit tampering | PostgreSQL trigger `trg_audit_log_append_only` rejects `UPDATE` and `DELETE` |
| Refresh replay | Single-use rotation + atomic Lua family revocation |
| Non-local invite token leak | Raw `invite_token` suppressed unless `ENVIRONMENT=local` |
