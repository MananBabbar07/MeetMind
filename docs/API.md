# API Reference (Phases 1 & 2)

Base path for domain routes: `/api/v1`

## Headers & Error Envelope

- `Authorization: Bearer <access_token>` (required for protected routes)
- `X-Request-ID`: optional correlation ID; echoed on responses or generated as UUIDv4

```json
{
  "error": {
    "code": "STRING_ERROR_CODE",
    "message": "Human readable summary",
    "request_id": "uuid-or-caller-id",
    "details": {}
  }
}
```

## Health

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health/live` | None | Liveness probe (`200`) |
| `GET` | `/health/ready` | None | Readiness probe verifying PostgreSQL and Redis (`200`/`503`) |

## Auth

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | None | Register account (`201`) |
| `POST` | `/api/v1/auth/login` | None | Authenticate (`200`) |
| `POST` | `/api/v1/auth/refresh` | Body token | Rotate refresh token; reuse revokes family (`200`/`401`) |
| `POST` | `/api/v1/auth/logout` | Bearer | Revoke access `jti` + refresh family (`200`) |
| `GET` | `/api/v1/auth/me` | Bearer | Current user and memberships (`200`) |

## Organizations, Policies, Quotas & Audit

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/orgs` | Authenticated | Create org (`201`) |
| `GET` | `/api/v1/orgs` | Authenticated | List caller orgs (`200`) |
| `POST` | `/api/v1/orgs/invitations/accept` | Authenticated | Accept invitation (`201`) |
| `GET` | `/api/v1/orgs/{org_id}` | `org:read` | Org details (`200`) |
| `PATCH` | `/api/v1/orgs/{org_id}` | `org:update` | Update org (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/members` | `member:read` | List members (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/invitations` | `member:invite` | Invite member; `invite_token` returned only when `ENVIRONMENT=local` (`201`) |
| `PATCH` | `/api/v1/orgs/{org_id}/members/{user_id}` | `member:role:update` | Update role (`200`) |
| `DELETE` | `/api/v1/orgs/{org_id}/members/{user_id}` | `member:remove` | Remove member (`204`) |
| `GET` | `/api/v1/orgs/{org_id}/policy` | `policy:read` | Read org policy (`pii_mode`, `judge_threshold`, etc.) (`200`) |
| `PATCH` | `/api/v1/orgs/{org_id}/policy` | `policy:update` | Update org policy (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/quota` | `quota:read` | Read org quota limits (`200`) |
| `PATCH` | `/api/v1/orgs/{org_id}/quota` | `quota:update` | Update quota limits (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/usage` | `quota:read` | Live usage snapshot (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/usage/flush` | `quota:update` | Drain Redis usage counters to Postgres (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/audit-logs` | `audit:read` | Filtered paginated audit logs (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/metrics/kappa` | `audit:read` | Cohen's kappa between judge verdicts and human labels (`200`) |

## Meetings & Permissions

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/orgs/{org_id}/meetings` | `meeting:create` | Create meeting (`status=created`) (`201`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings` | `org:read` | List accessible meetings (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}` | `meeting:view` | Read meeting (audit-logged) (`200`) |
| `PATCH` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}` | `meeting:edit` | Update meeting (`200`) |
| `DELETE` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}` | `meeting:delete` | Delete meeting (`204`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions` | `meeting:share` | List grants (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions` | `meeting:share` | Upsert grant (`200`) |
| `DELETE` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions/{user_id}` | `meeting:share` | Revoke grant (`204`) |

## Phase 2 Batch Pipeline, Review & Embeddings

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/upload-url` | `meeting:edit` | Presigned S3/local PUT URL (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/upload` | `meeting:edit` | Streamed multipart audio upload, magic-byte & quota check, enqueues pipeline (`?sync=true` optional) (`202`) |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/process` | `meeting:edit` | Trigger/resume/retry pipeline (`?force=true`, `?sync=true`) (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/status` | `meeting:view` | Current status, latest job, stage runs, transitions, LLM token/cost summary (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/transcript` | `meeting:view` | Transcript metadata & segments including `is_quarantined`, `redacted_text`, sentiment (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/items` | `meeting:view` | Action items, decisions, open questions with reviewer/judge scores & `needs_review` (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/summary` | `meeting:view` | Meeting summary, prompt version, and overall sentiment (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/{item_type}/{item_id}/approve` | `meeting:edit` | Approve item and record `human_labels` row (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/{item_type}/{item_id}/reject` | `meeting:edit` | Reject item with optional reason and record `human_labels` row (`200`) |
| `PATCH` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/{item_type}/{item_id}` | `meeting:edit` | Edit item, store `item_revisions` snapshot, re-embed if finalized (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/{item_type}/{item_id}/revisions` | `meeting:view` | Edit revision history (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/bulk-approve` | `meeting:edit` | Bulk approve draft non-finalized items (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/finalize` | `meeting:edit` | Finalize meeting, lock items, generate pgvector embeddings (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/embeddings` | `meeting:view` | Stored embedding chunk metadata (`200`) |


## Phase 3 Q&A, Voice & Hard Delete

| Method | Path | Permission | Description |
| --- | --- | --- | --- |
| `DELETE` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}` | `meeting:admin_all` (owner/admin only) | Hard-deletes audio objects, transcript, segments, items, revisions, `pii_mappings`, embeddings, and citing `qa_messages`; retains content-free `audit_log` entry (`204`) |
| `POST` | `/api/v1/orgs/{org_id}/qa/ask` | `org:read` | Hybrid RAG text question (`delivery`: `text`\|`speech`, optional filters `meeting_ids`, `date_from`, `date_to`, `speaker`, `include_drafts`) (`200`) |
| `POST` | `/api/v1/orgs/{org_id}/qa/ask/voice` | `org:read` | Multipart voice question (STT via `VoiceClient` -> RAG -> LLM -> optional Piper TTS cache URL) (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/qa/tts/{cache_id}` | `org:read` | Stream cached TTS WAV output scoped to org (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/qa/sessions` | `org:read` | List caller's Q&A sessions (`200`) |
| `GET` | `/api/v1/orgs/{org_id}/qa/sessions/{session_id}` | `org:read` | Read Q&A session with messages & citations (`200`) |
| `DELETE` | `/api/v1/orgs/{org_id}/qa/sessions/{session_id}` | `org:read` | Delete caller's Q&A session (`204`) |


## Phase 4 Live, Consent & Metrics Endpoints

| Method | Path | Auth / Permission | Description |
| --- | --- | --- | --- |
| `POST` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/consent` | `meeting:edit` | Record `consent_records` row (`upload` or `live`) (`201`) |
| `GET` | `/api/v1/orgs/{org_id}/meetings/{meeting_id}/consent` | `meeting:view` | List consent acknowledgments (`200`) |
| `WS` | `/api/v1/live/ws` | First-message JWT + `meeting:edit` | Versioned live audio streaming, captions, advisory candidates, text Q&A, stop handoff (see `docs/LIVE_PROTOCOL.md`) |
| `GET` | `/metrics` | None | Prometheus exposition metrics (`meetmind_live_sessions_active`, caption latency histogram, queue depth, errors, LLM cost per org) |
