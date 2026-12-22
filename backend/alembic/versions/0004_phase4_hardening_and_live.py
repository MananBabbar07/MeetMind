from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_phase4_hardening_and_live"
down_revision: str | Sequence[str] | None = "0003_phase3_retention_rag_qa"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("DELETE FROM pii_mappings")
    op.add_column(
        "pii_mappings",
        sa.Column("ciphertext", sa.Text(), server_default="", nullable=False),
    )
    op.add_column(
        "pii_mappings",
        sa.Column("nonce", sa.String(length=64), server_default="", nullable=False),
    )
    op.add_column(
        "pii_mappings",
        sa.Column("wrapped_dek", sa.Text(), server_default="", nullable=False),
    )
    op.add_column(
        "pii_mappings",
        sa.Column("key_id", sa.String(length=64), server_default="v1", nullable=False),
    )
    op.drop_column("pii_mappings", "original_value")
    op.alter_column("pii_mappings", "ciphertext", server_default=None)
    op.alter_column("pii_mappings", "nonce", server_default=None)
    op.alter_column("pii_mappings", "wrapped_dek", server_default=None)
    op.alter_column("pii_mappings", "key_id", server_default=None)

    op.add_column(
        "transcripts",
        sa.Column("is_superseded", sa.Boolean(), server_default=sa.false(), nullable=False),
    )

    op.add_column(
        "org_quotas",
        sa.Column("max_live_minutes", sa.Integer(), server_default="300", nullable=False),
    )
    op.add_column(
        "org_quotas",
        sa.Column(
            "max_concurrent_live_sessions", sa.Integer(), server_default="10", nullable=False
        ),
    )
    op.add_column(
        "org_usage",
        sa.Column("live_minutes_used", sa.Integer(), server_default="0", nullable=False),
    )

    op.create_table(
        "consent_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("meeting_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notice_version", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source IN ('upload', 'live')", name="ck_consent_records_consent_source"
        ),
        sa.ForeignKeyConstraint(["meeting_id"], ["meetings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consent_records_org_id", "consent_records", ["org_id"])
    op.create_index("ix_consent_records_meeting_id", "consent_records", ["meeting_id"])
    op.create_index(
        "ix_consent_records_meeting_user",
        "consent_records",
        ["meeting_id", "user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_consent_records_meeting_user", table_name="consent_records")
    op.drop_index("ix_consent_records_meeting_id", table_name="consent_records")
    op.drop_index("ix_consent_records_org_id", table_name="consent_records")
    op.drop_table("consent_records")

    op.drop_column("org_usage", "live_minutes_used")
    op.drop_column("org_quotas", "max_concurrent_live_sessions")
    op.drop_column("org_quotas", "max_live_minutes")
    op.drop_column("transcripts", "is_superseded")

    op.add_column(
        "pii_mappings",
        sa.Column("original_value", sa.Text(), server_default="", nullable=False),
    )
    op.alter_column("pii_mappings", "original_value", server_default=None)
    op.drop_column("pii_mappings", "key_id")
    op.drop_column("pii_mappings", "wrapped_dek")
    op.drop_column("pii_mappings", "nonce")
    op.drop_column("pii_mappings", "ciphertext")
