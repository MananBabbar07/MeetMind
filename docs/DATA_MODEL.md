# Data Model

## Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ memberships : has
    organizations ||--o{ memberships : contains
    organizations ||--o{ org_invitations : sends
    organizations ||--|| org_policies : configures
    organizations ||--|| org_quotas : limits
    organizations ||--o{ org_usage : tracks
    organizations ||--o{ meetings : owns
    organizations ||--o{ audit_log : logs
    users ||--o{ audit_log : acts
    meetings ||--o{ meeting_participants : includes
    meetings ||--o{ meeting_permissions : grants
    users ||--o{ meeting_permissions : receives
    meetings ||--o{ transcripts : produces
    transcripts ||--o{ transcript_segments : splits_into
    meeting_participants ||--o{ transcript_segments : speaks
    meetings ||--o{ action_items : yields
    meetings ||--o{ decisions : yields
    meetings ||--o{ open_questions : yields
    transcript_segments ||--o{ action_items : grounds
    transcript_segments ||--o{ decisions : grounds
    transcript_segments ||--o{ open_questions : grounds
    meetings ||--o{ embeddings : indexed_as
    transcript_segments ||--o{ embeddings : embedded_from

    users {
        uuid id PK
        string email UK
        string full_name
        string password_hash
        bool is_active
        timestamptz created_at
        timestamptz updated_at
    }
    organizations {
        uuid id PK
        string name
        string slug UK
        uuid created_by FK
        timestamptz created_at
        timestamptz updated_at
    }
    memberships {
        uuid id PK
        uuid org_id FK
        uuid user_id FK
        enum role
        timestamptz created_at
        timestamptz updated_at
    }
    org_invitations {
        uuid id PK
        uuid org_id FK
        string email
        enum role
        string token_hash UK
        uuid invited_by FK
        timestamptz expires_at
        timestamptz accepted_at
    }
    meetings {
        uuid id PK
        uuid org_id FK
        uuid created_by FK
        string title
        enum status
        int duration_seconds
        bigint audio_size_bytes
        string audio_storage_key
        bool consent_recorded
    }
    meeting_participants {
        uuid id PK
        uuid meeting_id FK
        uuid user_id FK
        string display_name
        string email
        string speaker_label
        bool consent_given
    }
    meeting_permissions {
        uuid id PK
        uuid meeting_id FK
        uuid user_id FK
        enum role
        uuid granted_by FK
    }
    audit_log {
        uuid id PK
        uuid org_id FK
        uuid actor_user_id FK
        string action
        string resource_type
        string resource_id
        string request_id
        string ip_address
        jsonb details
        timestamptz created_at
    }
    org_quotas {
        uuid id PK
        uuid org_id UK
        int max_meeting_minutes
        bigint max_storage_bytes
        int max_requests
    }
    org_usage {
        uuid id PK
        uuid org_id FK
        date period_date
        int meeting_minutes_used
        bigint storage_bytes_used
        int requests_used
    }
    org_policies {
        uuid id PK
        uuid org_id UK
        bool pii_redaction_enabled
        jsonb redacted_entity_types
        jsonb require_approval_agents
        bool judge_enabled
        float live_confidence_threshold
        bool consent_required
        int retention_days
    }
    transcripts {
        uuid id PK
        uuid meeting_id FK
        enum kind
        string language
        string model_name
        float word_error_rate
    }
    transcript_segments {
        uuid id PK
        uuid transcript_id FK
        uuid meeting_id FK
        uuid participant_id FK
        string speaker_label
        int start_ms
        int end_ms
        text text
        text redacted_text
        float confidence
        int sequence_num
    }
    action_items {
        uuid id PK
        uuid org_id FK
        uuid meeting_id FK
        uuid transcript_segment_id FK
        text text
        uuid assignee_user_id FK
        string assignee_name
        date due_date
        int timestamp_start_ms
        int timestamp_end_ms
        text source_quote
        enum status
        float judge_score
    }
    decisions {
        uuid id PK
        uuid org_id FK
        uuid meeting_id FK
        uuid transcript_segment_id FK
        text text
        text rationale
        int timestamp_start_ms
        int timestamp_end_ms
        text source_quote
        enum status
        float judge_score
    }
    open_questions {
        uuid id PK
        uuid org_id FK
        uuid meeting_id FK
        uuid transcript_segment_id FK
        text text
        int timestamp_start_ms
        int timestamp_end_ms
        text source_quote
        enum status
        float judge_score
    }
    embeddings {
        uuid id PK
        uuid org_id FK
        uuid meeting_id FK
        uuid transcript_segment_id FK
        string source_type
        uuid source_id
        text content
        vector_384 embedding
        string model_name
    }
```

## Schema Conventions

- **UUID primary keys** (`gen_random_uuid()`): prevent enumeration and allow safe cross-service ID generation.
- **Timezone-aware timestamps** (`TIMESTAMPTZ`): all timestamps stored in UTC.
- **Non-native enums** (`VARCHAR` + `CHECK` constraint): avoids PostgreSQL `ALTER TYPE` transactional migration friction when statuses evolve.
- **Tenant scoping**: pipeline tables (`action_items`, `decisions`, `open_questions`, `embeddings`) carry `org_id` directly for efficient permission-aware filtering and index selectivity without extra joins.

## Per-Table Rationale

### Active Phase 1 Tables
- `users`: global identity store; emails normalized to lowercase with unique index; Argon2id `password_hash`.
- `organizations`: tenant boundary identified by UUID and unique URL-safe `slug`.
- `memberships`: maps `(org_id, user_id)` uniquely to `OrgRole` (`owner`, `admin`, `member`, `guest`).
- `org_invitations`: stores SHA-256 `token_hash` (never raw token), role, expiration, and acceptance timestamp.
- `meetings`: core meeting record including lifecycle `status`, duration/size fields for quotas, storage key for Phase 2 audio, and `consent_recorded` compliance flag.
- `meeting_participants`: separates attendees (including external non-user guests and `speaker_label` diarization mappings) from authenticated `users`, while tracking per-participant `consent_given`.
- `meeting_permissions`: explicit `(meeting_id, user_id)` grants (`owner`, `editor`, `viewer`) layered on org roles.
- `audit_log`: append-only security log (`created_at` only, no `updated_at`). Enforced at the database layer via `trg_audit_log_append_only` raising an exception on `UPDATE` or `DELETE`. Uses `ON DELETE SET NULL` on FKs so deleting users/orgs preserves audit history.
- `org_quotas`: per-org ceiling values (`max_meeting_minutes`, `max_storage_bytes`, `max_requests`).
- `org_usage`: durable daily rollups keyed by `(org_id, period_date)`. Updated atomically via `ON CONFLICT DO UPDATE` when Redis counters flush.
- `org_policies`: per-org guardrail configuration (PII toggle, entity list, approval-required agents, judge toggle, live threshold, consent requirement, retention days).

### Reserved Phase 2-4 Tables
- `transcripts`: distinguishes `live` vs `batch` transcripts per meeting with model metadata and optional evaluation WER.
- `transcript_segments`: timestamped utterances (`start_ms`, `end_ms`, `sequence_num`) storing both raw `text` and `redacted_text` for safe LLM prompts, plus optional `participant_id` linked after diarization.
- `action_items`: requires non-null `timestamp_start_ms`, `timestamp_end_ms`, and `source_quote` at schema level so ungrounded outputs cannot be persisted; tracks `judge_score` and human review columns.
- `decisions`: mirrors citation and verification guarantees for extracted decisions with optional `rationale`.
- `open_questions`: stores extracted unresolved questions with timestamp citations and judge score.
- `embeddings`: `pgvector` `vector(384)` column with HNSW cosine index (`m=16, ef_construction=64`) and composite `(org_id, meeting_id)` index for fast permission-aware Phase 3 RAG. `384` matches compact local embedding models (`BAAI/bge-small-en-v1.5`, `all-MiniLM-L6-v2`); changing dimensions later requires an explicit Alembic migration.


## Migration `0002_phase2_pipeline` Rationale

Phase 2 activates the batch pipeline tables and adds persistence for observability, resumability, privacy, and human feedback:

### Altered Tables
- `meetings`: canonical 9-state lifecycle check constraint (`created`, `uploaded`, `transcribing`, `diarizing`, `analyzing`, `reviewing`, `awaiting_approval`, `finalized`, `failed`), plus `normalized_audio_storage_key`, `original_filename`, `content_type`, `summary`, `summary_prompt_version`, `overall_sentiment`, `overall_sentiment_score`, and `finalized_at`.
- `org_policies`: `pii_mode` (`redact`, `mask`, `off`), `judge_threshold` (default `0.7`), and `injection_llm_classifier_enabled` (default `false`).
- `transcripts`: `diarization_status` (`pending`, `completed`, `skipped_no_token`, `failed_fallback`) and `speaker_count`.
- `transcript_segments`: `words_json` (word timestamps & probabilities for max-overlap alignment), `is_quarantined`, `quarantine_reason`, `sentiment_label`, and `sentiment_score`.
- `action_items`, `decisions`, `open_questions`: shared verification columns (`segment_ids`, `redacted_text`, `redacted_source_quote`, `prompt_version`, `review_verdict`, `review_reason`, `judge_faithfulness`, `judge_specificity`, `judge_completeness`, `judge_rationale`, `judge_model`, `judge_prompt_version`, `needs_review`, `revision`, `is_finalized`, plus `reviewed_by`/`reviewed_at` on `open_questions`).
- `embeddings`: `start_ms`, `end_ms`, and `speaker_label` metadata for Phase 3 timestamp-cited permission-aware RAG.

### New Tables
- `pipeline_jobs`: tracks each batch processing run (`attempt`, `status`, `current_stage`, `error_message`, timestamps).
- `pipeline_stage_runs`: per-stage execution records (`duration_ms`, `status` including `skipped`, `metadata_json`, `error_message`) enabling idempotent resume after failure.
- `meeting_status_transitions`: immutable history of every meeting state transition with actor and reason.
- `pii_mappings`: server-side reversible vault mapping placeholders (`<EMAIL_ADDRESS_1>`) to originals per `(meeting_id, placeholder)`; never sent to LLMs.
- `item_revisions`: immutable edit history (`previous_payload`, `new_payload`, `revision`, `edited_by`, `reason`) keeping finalized outputs auditable.
- `human_labels`: records binary judge verdict vs human approve/reject verdict for org- and agent-scoped Cohen's kappa computation.
- `llm_usage`: per-call telemetry (`agent_name`, `provider`, `model`, `prompt_version`, `prompt_tokens`, `completion_tokens`, `cost_usd`, `latency_ms`).


## Migration `0003_phase3_retention_rag_qa` Rationale

- `org_policies.audio_retention_days` (default `30`, `0` = purge after processing) & `transcript_retention_days` (default `null` = keep): configurable retention windows per tenant.
- `meetings.audio_purged`/`audio_purged_at` & `transcript_purged`/`transcript_purged_at`: explicit lifecycle flags so purging audio never hides transcripts unless transcript retention runs.
- `org_quotas.max_voice_seconds` & `org_usage.voice_seconds_used`: meter spoken voice Q&A usage alongside requests, minutes, and storage.
- `embeddings.search_vector`: PostgreSQL stored generated `tsvector` (`to_tsvector('english', content)`) with GIN index `ix_embeddings_search_vector_gin`, always synchronized automatically with `content`.
- `qa_sessions` & `qa_messages`: persist conversation history, question source (`text`/`voice`), delivery (`text`/`speech`), citations, retrieval debug scores, `llm_usage_id`, latency, and optional TTS cache key.
- `qa_message_meetings`: join table tracking which meetings each answer cited so `DELETE /meetings/{id}` cleanly deletes every answer referencing a deleted meeting.


## Migration `0004_phase4_hardening_and_live` Rationale

- `pii_mappings`: dropped plaintext `original_value`; added AES-256-GCM envelope columns (`ciphertext`, `nonce`, `wrapped_dek`, `key_id`). Existing pre-0004 rows cleared during upgrade so no unencrypted originals remain.
- `consent_records`: server-side consent proof (`org_id`, `meeting_id`, `user_id`, `acknowledged_at`, `notice_version`, `source` in `upload|live`).
- `transcripts.is_superseded`: marks `live_draft` transcripts superseded when Phase 2 batch transcription finishes.
- `org_quotas.max_live_minutes`, `org_quotas.max_concurrent_live_sessions`, `org_usage.live_minutes_used`: live session quota and concurrency controls.
