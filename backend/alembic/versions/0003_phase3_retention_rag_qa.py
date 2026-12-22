from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase3_retention_rag_qa"
down_revision: str | Sequence[str] | None = "0002_phase2_pipeline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "org_policies",
        sa.Column("audio_retention_days", sa.Integer(), server_default="30", nullable=False),
    )
    op.add_column(
        "org_policies",
        sa.Column("transcript_retention_days", sa.Integer(), nullable=True),
    )

    op.add_column(
        "meetings",
        sa.Column("audio_purged", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "meetings",
        sa.Column("audio_purged_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "meetings",
        sa.Column("transcript_purged", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "meetings",
        sa.Column("transcript_purged_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.add_column(
        "org_quotas",
        sa.Column("max_voice_seconds", sa.Integer(), server_default="36000", nullable=False),
    )
    op.add_column(
        "org_usage",
        sa.Column("voice_seconds_used", sa.Integer(), server_default="0", nullable=False),
    )

    op.execute(
        "ALTER TABLE embeddings ADD COLUMN search_vector tsvector "
        "GENERATED ALWAYS AS (to_tsvector('english', content)) STORED"
    )
    op.create_index(
        "ix_embeddings_search_vector_gin",
        "embeddings",
        ["search_vector"],
        unique=False,
        postgresql_using="gin",
    )

    op.create_table(
        "qa_sessions",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=True),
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
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_qa_sessions_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_qa_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_qa_sessions")),
    )
    op.create_index(op.f("ix_qa_sessions_org_id"), "qa_sessions", ["org_id"], unique=False)
    op.create_index(op.f("ix_qa_sessions_user_id"), "qa_sessions", ["user_id"], unique=False)

    op.create_table(
        "qa_messages",
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column(
            "question_source",
            sa.Enum(
                "text",
                "voice",
                name="qa_question_source",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column(
            "insufficient_evidence",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column(
            "citations_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "retrieval_debug_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("llm_usage_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("latency_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "delivery",
            sa.Enum(
                "text",
                "speech",
                name="qa_delivery",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("tts_storage_key", sa.String(length=512), nullable=True),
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
            ["llm_usage_id"],
            ["llm_usage.id"],
            name=op.f("fk_qa_messages_llm_usage_id_llm_usage"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["org_id"],
            ["organizations.id"],
            name=op.f("fk_qa_messages_org_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["qa_sessions.id"],
            name=op.f("fk_qa_messages_session_id_qa_sessions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_qa_messages_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_qa_messages")),
    )
    op.create_index(op.f("ix_qa_messages_org_id"), "qa_messages", ["org_id"], unique=False)
    op.create_index(op.f("ix_qa_messages_session_id"), "qa_messages", ["session_id"], unique=False)

    op.create_table(
        "qa_message_meetings",
        sa.Column("qa_message_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["meeting_id"],
            ["meetings.id"],
            name=op.f("fk_qa_message_meetings_meeting_id_meetings"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["qa_message_id"],
            ["qa_messages.id"],
            name=op.f("fk_qa_message_meetings_qa_message_id_qa_messages"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("qa_message_id", "meeting_id", name=op.f("pk_qa_message_meetings")),
    )
    op.create_index(
        op.f("ix_qa_message_meetings_meeting_id"),
        "qa_message_meetings",
        ["meeting_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("qa_message_meetings")
    op.drop_table("qa_messages")
    op.drop_table("qa_sessions")
    op.drop_index("ix_embeddings_search_vector_gin", table_name="embeddings")
    op.drop_column("embeddings", "search_vector")
    op.drop_column("org_usage", "voice_seconds_used")
    op.drop_column("org_quotas", "max_voice_seconds")
    op.drop_column("meetings", "transcript_purged_at")
    op.drop_column("meetings", "transcript_purged")
    op.drop_column("meetings", "audio_purged_at")
    op.drop_column("meetings", "audio_purged")
    op.drop_column("org_policies", "transcript_retention_days")
    op.drop_column("org_policies", "audio_retention_days")
