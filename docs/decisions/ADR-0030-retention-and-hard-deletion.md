# ADR-0030: Retention Policies and Hard Meeting Deletion

- **Status:** Accepted
- **Context:** Recorded meetings contain sensitive audio and PII transcripts. Organizations require configurable retention windows and a true hard-delete path that leaves no residual content in storage, embeddings, or Q&A history.
- **Options considered:**
  - *Separate `audio_retention_days` (default `30`, `0` = purge after processing) and `transcript_retention_days` (default `null` = keep) + Celery beat purge + owner/admin hard `DELETE /meetings/{id}`* — Pros: satisfies storage/compliance minimization while keeping searchable transcripts when desired, guarantees complete erasure across Storage/DB/Q&A on explicit delete, preserves minimal tamper-proof `audit_log` entry without content. Cons: audio cannot be re-transcribed after purge.
  - *Soft-delete flag only (`deleted_at`)* — Pros: trivial undo. Cons: fails privacy/erasure guarantees and leaves PII in storage and vector indexes.
- **Decision:** Add `audio_retention_days` and `transcript_retention_days` on `org_policies`, `audio_purged`/`audio_purged_at`/`transcript_purged` on `meetings`, daily Celery beat purge task (`purge_expired_audio`), and restrict `DELETE /meetings/{id}` to org `owner`/`admin` (`MEETING_ADMIN_ALL`). Hard delete removes original + normalized audio objects, cascades all meeting rows, deletes `qa_messages` linked via `qa_message_meetings`, and appends only a content-free `audit_log` record.
- **Why:** Aligns privacy compliance with operational flexibility (`audio_retention_days=0` purges audio without hiding retained transcripts; `transcript_purged=True` hides purged transcripts from retrieval).
- **Consequences:** `test_meetings_permissions_api.py` updates delete expectation so only org `owner`/`admin` may hard-delete meetings.
- **Revisit-when:** GDPR/CCPA requires automated user-level erasure requests across multi-speaker transcripts.
