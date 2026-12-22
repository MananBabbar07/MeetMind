import enum
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, str_enum_type

DEFAULT_REDACTED_ENTITIES: list[str] = [
    "PERSON",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "CREDIT_CARD",
    "US_SSN",
]
DEFAULT_APPROVAL_AGENTS: list[str] = ["action_item", "decision"]


class PIIMode(enum.StrEnum):
    REDACT = "redact"
    MASK = "mask"
    OFF = "off"


class OrgPolicy(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "org_policies"

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    pii_redaction_enabled: Mapped[bool] = mapped_column(
        sa.Boolean, default=True, server_default=sa.true(), nullable=False
    )
    pii_mode: Mapped[PIIMode] = mapped_column(
        str_enum_type(PIIMode, "pii_mode"),
        default=PIIMode.REDACT,
        server_default=PIIMode.REDACT.value,
        nullable=False,
    )
    redacted_entity_types: Mapped[list[str]] = mapped_column(
        JSONB,
        default=lambda: list(DEFAULT_REDACTED_ENTITIES),
        server_default=sa.text(
            '\'["PERSON","EMAIL_ADDRESS","PHONE_NUMBER","CREDIT_CARD","US_SSN"]\'::jsonb'
        ),
        nullable=False,
    )
    require_approval_agents: Mapped[list[str]] = mapped_column(
        JSONB,
        default=lambda: list(DEFAULT_APPROVAL_AGENTS),
        server_default=sa.text('\'["action_item","decision"]\'::jsonb'),
        nullable=False,
    )
    judge_enabled: Mapped[bool] = mapped_column(
        sa.Boolean, default=True, server_default=sa.true(), nullable=False
    )
    judge_threshold: Mapped[float] = mapped_column(
        sa.Float, default=0.7, server_default="0.7", nullable=False
    )
    injection_llm_classifier_enabled: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    live_confidence_threshold: Mapped[float] = mapped_column(
        sa.Float, default=0.75, server_default="0.75", nullable=False
    )
    consent_required: Mapped[bool] = mapped_column(
        sa.Boolean, default=True, server_default=sa.true(), nullable=False
    )
    retention_days: Mapped[int] = mapped_column(
        sa.Integer, default=365, server_default="365", nullable=False
    )
    audio_retention_days: Mapped[int] = mapped_column(
        sa.Integer, default=30, server_default="30", nullable=False
    )
    transcript_retention_days: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
