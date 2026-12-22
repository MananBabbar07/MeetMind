from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase2_pipeline"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _add_verification_columns(table: str) -> None:
    op.add_column(
        table,
        sa.Column(
            "segment_ids",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(table, sa.Column("redacted_text", sa.Text(), nullable=True))
    op.add_column(table, sa.Column("redacted_source_quote", sa.Text(), nullable=True))
    op.add_column(table, sa.Column("prompt_version", sa.String(length=64), nullable=True))
    op.add_column(
        table,
        sa.Column("review_verdict", sa.String(length=32), nullable=True),
    )
    op.add_column(table, sa.Column("review_reason", sa.Text(), nullable=True))
    op.add_column(table, sa.Column("judge_faithfulness", sa.Float(), nullable=True))
    op.add_column(table, sa.Column("judge_specificity", sa.Float(), nullable=True))
    op.add_column(table, sa.Column("judge_completeness", sa.Float(), nullable=True))
    op.add_column(table, sa.Column("judge_rationale", sa.Text(), nullable=True))
    op.add_column(table, sa.Column("judge_model", sa.String(length=128), nullable=True))
    op.add_column(table, sa.Column("judge_prompt_version", sa.String(length=64), nullable=True))
    op.add_column(
        table,
        sa.Column("needs_review", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        table,
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column(
        table,
        sa.Column("is_finalized", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_check_constraint(
        f"ck_{table}_review_verdict",
        table,
        "review_verdict IS NULL OR review_verdict IN "
        "('supported', 'partially_supported', 'unsupported')",
    )


def _drop_verification_columns(table: str) -> None:
    op.drop_constraint(f"ck_{table}_review_verdict", table, type_="check")
    for col in (
        "is_finalized",
        "revision",
        "needs_review",
        "judge_prompt_version",
        "judge_model",
        "judge_rationale",
        "judge_completeness",
        "judge_specificity",
        "judge_faithfulness",
        "review_reason",
        "review_verdict",
        "prompt_version",
        "redacted_source_quote",
        "redacted_text",
        "segment_ids",
    ):
        op.drop_column(table, col)


def upgrade() -> None:
    op.drop_constraint(op.f("ck_meetings_meeting_status"), "meetings", type_="check")
    op.execute(
        "UPDATE meetings SET status = 'created' "
        "WHERE status IN ('scheduled', 'live', 'processing', 'completed')"
    )
    op.create_check_constraint(
        op.f("ck_meetings_meeting_status"),
        "meetings",
        "status IN ('created', 'uploaded', 'transcribing', 'diarizing', "
        "'analyzing', 'reviewing', 'awaiting_approval', 'finalized', 'failed')",
    )
    op.add_column(
        "meetings",
        sa.Column("normalized_audio_storage_key", sa.String(length=512), nullable=True),
    )
    op.add_column(
        "meetings",
        sa.Column("original_filename", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "meetings",
        sa.Column("content_type", sa.String(length=128), nullable=True),
    )
    op.add_column("meetings", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column(
        "meetings",
        sa.Column("summary_prompt_version", sa.String(length=64), nullable=True),
    )
    op.add_column("meetings", sa.Column("overall_sentiment", sa.String(length=32), nullable=True))
    op.add_column("meetings", sa.Column("overall_sentiment_score", sa.Float(), nullable=True))
    op.add_column(
        "meetings",
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column(
        "org_policies",
        sa.Column(
            "pii_mode",
            sa.String(length=16),
            server_default="redact",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "pii_mode",
        "org_policies",
        "pii_mode IN ('redact', 'mask', 'off')",
    )
    op.add_column(
        "org_policies",
        sa.Column("judge_threshold", sa.Float(), server_default="0.7", nullable=False),
    )
    op.add_column(
        "org_policies",
        sa.Column(
            "injection_llm_classifier_enabled",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )

    op.add_column(
        "transcripts",
        sa.Column(
            "diarization_status",
            sa.String(length=32),
            server_default="pending",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "diarization_status",
        "transcripts",
        "diarization_status IN ('pending', 'completed', 'skipped_no_token', 'failed_fallback')",
    )
    op.add_column(
        "transcripts",
        sa.Column("speaker_count", sa.Integer(), server_default="0", nullable=False),
    )

    op.add_column(
        "transcript_segments",
        sa.Column("words_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "transcript_segments",
        sa.Column("is_quarantined", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "transcript_segments",
        sa.Column("quarantine_reason", sa.Text(), nullable=True),
    )
    op.add_column(
        "transcript_segments",
        sa.Column("sentiment_label", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "transcript_segments",
        sa.Column("sentiment_score", sa.Float(), nullable=True),
    )

    _add_verification_columns("action_items")
    _add_verification_columns("decisions")
    _add_verification_columns("open_questions")
    op.add_column(
        "open_questions",
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "open_questions",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_open_questions_reviewed_by_users"),
        "open_questions",
        "users",
        ["reviewed_by"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "embeddings",
        sa.Column("start_ms", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "embeddings",
        sa.Column("end_ms", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "embeddings",
        sa.Column("speaker_label", sa.String(length=64), nullable=True),
    )

    op.create_table(
        "pipeline_jobs",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "running",
                "completed",
                "failed",
                name="pipeline_job_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("current_stage", sa.String(length=64), nullable=True),
        sa.Column("attempt", sa.Integer(), server_default="1", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name=op.f("fk_pipeline_jobs_meeting_id_meetings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_pipeline_jobs_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pipeline_jobs")),
    )
    op.create_index(
        op.f("ix_pipeline_jobs_meeting_id"), "pipeline_jobs", ["meeting_id"], unique=False
    )
    op.create_index(op.f("ix_pipeline_jobs_org_id"), "pipeline_jobs", ["org_id"], unique=False)

    op.create_table(
        "pipeline_stage_runs",
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stage", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "pending",
                "running",
                "completed",
                "failed",
                "skipped",
                name="pipeline_stage_status",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("attempt", sa.Integer(), server_default="1", nullable=False),
        sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["pipeline_jobs.id"],
            name=op.f("fk_pipeline_stage_runs_job_id_pipeline_jobs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name=op.f("fk_pipeline_stage_runs_meeting_id_meetings"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pipeline_stage_runs")),
    )
    op.create_index(
        op.f("ix_pipeline_stage_runs_job_id"), "pipeline_stage_runs", ["job_id"], unique=False
    )
    op.create_index(
        op.f("ix_pipeline_stage_runs_meeting_id"),
        "pipeline_stage_runs",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        "ix_pipeline_stage_runs_meeting_stage",
        "pipeline_stage_runs",
        ["meeting_id", "stage", "status"],
        unique=False,
    )

    op.create_table(
        "meeting_status_transitions",
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_status", sa.String(length=64), nullable=False),
        sa.Column("to_status", sa.String(length=64), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_meeting_status_transitions_actor_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name=op.f("fk_meeting_status_transitions_meeting_id_meetings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_meeting_status_transitions_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_meeting_status_transitions")),
    )
    op.create_index(
        op.f("ix_meeting_status_transitions_meeting_id"),
        "meeting_status_transitions",
        ["meeting_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_meeting_status_transitions_org_id"),
        "meeting_status_transitions",
        ["org_id"],
        unique=False,
    )

    op.create_table(
        "pii_mappings",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("placeholder", sa.String(length=128), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("original_value", sa.Text(), nullable=False),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name=op.f("fk_pii_mappings_meeting_id_meetings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_pii_mappings_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pii_mappings")),
        sa.UniqueConstraint("meeting_id", "placeholder", name=op.f("uq_pii_mappings_meeting_id")),
    )
    op.create_index(
        op.f("ix_pii_mappings_meeting_id"), "pii_mappings", ["meeting_id"], unique=False
    )
    op.create_index(op.f("ix_pii_mappings_org_id"), "pii_mappings", ["org_id"], unique=False)

    op.create_table(
        "item_revisions",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_type", sa.String(length=32), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("previous_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("new_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("edited_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["edited_by"],
            ["users.id"],
            name=op.f("fk_item_revisions_edited_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name=op.f("fk_item_revisions_meeting_id_meetings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_item_revisions_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_item_revisions")),
    )
    op.create_index("ix_item_revisions_item", "item_revisions", ["item_type", "item_id"])
    op.create_index(
        op.f("ix_item_revisions_meeting_id"), "item_revisions", ["meeting_id"], unique=False
    )
    op.create_index(op.f("ix_item_revisions_org_id"), "item_revisions", ["org_id"], unique=False)

    op.create_table(
        "human_labels",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("item_type", sa.String(length=32), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "judge_verdict",
            sa.Enum(
                "pass",
                "fail",
                name="judge_verdict",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("judge_score", sa.Float(), nullable=True),
        sa.Column(
            "human_verdict",
            sa.Enum(
                "approved",
                "rejected",
                name="human_verdict",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("labeled_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["labeled_by"],
            ["users.id"],
            name=op.f("fk_human_labels_labeled_by_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name=op.f("fk_human_labels_meeting_id_meetings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_human_labels_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_human_labels")),
    )
    op.create_index("ix_human_labels_org_item_type", "human_labels", ["org_id", "item_type"])
    op.create_index(
        op.f("ix_human_labels_meeting_id"), "human_labels", ["meeting_id"], unique=False
    )

    op.create_table(
        "llm_usage",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agent_name", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model", sa.String(length=128), nullable=False),
        sa.Column("prompt_version", sa.String(length=64), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("cost_usd", sa.Float(), server_default="0", nullable=False),
        sa.Column("latency_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["pipeline_jobs.id"],
            name=op.f("fk_llm_usage_job_id_pipeline_jobs"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name=op.f("fk_llm_usage_meeting_id_meetings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_llm_usage_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_llm_usage")),
    )
    op.create_index("ix_llm_usage_org_meeting", "llm_usage", ["org_id", "meeting_id"])


def downgrade() -> None:
    op.drop_table("llm_usage")
    op.drop_table("human_labels")
    op.drop_table("item_revisions")
    op.drop_table("pii_mappings")
    op.drop_table("meeting_status_transitions")
    op.drop_table("pipeline_stage_runs")
    op.drop_table("pipeline_jobs")

    op.drop_column("embeddings", "speaker_label")
    op.drop_column("embeddings", "end_ms")
    op.drop_column("embeddings", "start_ms")

    op.drop_constraint(
        op.f("fk_open_questions_reviewed_by_users"), "open_questions", type_="foreignkey"
    )
    op.drop_column("open_questions", "reviewed_at")
    op.drop_column("open_questions", "reviewed_by")
    _drop_verification_columns("open_questions")
    _drop_verification_columns("decisions")
    _drop_verification_columns("action_items")

    op.drop_column("transcript_segments", "sentiment_score")
    op.drop_column("transcript_segments", "sentiment_label")
    op.drop_column("transcript_segments", "quarantine_reason")
    op.drop_column("transcript_segments", "is_quarantined")
    op.drop_column("transcript_segments", "words_json")

    op.drop_column("transcripts", "speaker_count")
    op.drop_constraint("diarization_status", "transcripts", type_="check")
    op.drop_column("transcripts", "diarization_status")

    op.drop_column("org_policies", "injection_llm_classifier_enabled")
    op.drop_column("org_policies", "judge_threshold")
    op.drop_constraint("pii_mode", "org_policies", type_="check")
    op.drop_column("org_policies", "pii_mode")

    op.drop_column("meetings", "finalized_at")
    op.drop_column("meetings", "overall_sentiment_score")
    op.drop_column("meetings", "overall_sentiment")
    op.drop_column("meetings", "summary_prompt_version")
    op.drop_column("meetings", "summary")
    op.drop_column("meetings", "content_type")
    op.drop_column("meetings", "original_filename")
    op.drop_column("meetings", "normalized_audio_storage_key")
    op.drop_constraint(op.f("ck_meetings_meeting_status"), "meetings", type_="check")
    op.execute(
        "UPDATE meetings SET status = 'scheduled' "
        "WHERE status NOT IN ('scheduled', 'live', 'uploaded', 'processing', "
        "'awaiting_approval', 'completed', 'failed')"
    )
    op.create_check_constraint(
        op.f("ck_meetings_meeting_status"),
        "meetings",
        "status IN ('scheduled', 'live', 'uploaded', 'processing', "
        "'awaiting_approval', 'completed', 'failed')",
    )
