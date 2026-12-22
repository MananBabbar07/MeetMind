import enum
import uuid
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum_type


class QADelivery(enum.StrEnum):
    TEXT = "text"
    SPEECH = "speech"


class QAQuestionSource(enum.StrEnum):
    TEXT = "text"
    VOICE = "voice"


class QASession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "qa_sessions"

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str | None] = mapped_column(sa.String(300), nullable=True)


class QAMessage(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "qa_messages"

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("qa_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    question: Mapped[str] = mapped_column(sa.Text, nullable=False)
    question_source: Mapped[QAQuestionSource] = mapped_column(
        str_enum_type(QAQuestionSource, "qa_question_source"),
        default=QAQuestionSource.TEXT,
        nullable=False,
    )
    answer: Mapped[str] = mapped_column(sa.Text, nullable=False)
    insufficient_evidence: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    citations_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=sa.text("'[]'::jsonb"), nullable=False
    )
    retrieval_debug_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=sa.text("'{}'::jsonb"), nullable=False
    )
    llm_usage_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("llm_usage.id", ondelete="SET NULL"),
        nullable=True,
    )
    latency_ms: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    delivery: Mapped[QADelivery] = mapped_column(
        str_enum_type(QADelivery, "qa_delivery"),
        default=QADelivery.TEXT,
        nullable=False,
    )
    tts_storage_key: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)


class QAMessageMeeting(Base):
    __tablename__ = "qa_message_meetings"

    qa_message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("qa_messages.id", ondelete="CASCADE"),
        primary_key=True,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
