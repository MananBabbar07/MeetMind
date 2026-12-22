import enum
import uuid
from datetime import date, datetime

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin

EMBEDDING_DIMENSIONS = 384


class TranscriptKind(enum.StrEnum):
    LIVE = "live"
    BATCH = "batch"


class ExtractedItemStatus(enum.StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    RESOLVED = "resolved"


class Transcript(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "transcripts"

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    kind: Mapped[TranscriptKind] = mapped_column(
        sa.Enum(TranscriptKind, name="transcript_kind", native_enum=False, create_constraint=True),
        nullable=False,
    )
    language: Mapped[str | None] = mapped_column(sa.String(16), nullable=True)
    model_name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    word_error_rate: Mapped[float | None] = mapped_column(sa.Float, nullable=True)


class TranscriptSegment(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "transcript_segments"
    __table_args__ = (sa.Index("ix_transcript_segments_meeting_time", "meeting_id", "start_ms"),)

    transcript_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("transcripts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    participant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meeting_participants.id", ondelete="SET NULL"),
        nullable=True,
    )
    speaker_label: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    start_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    redacted_text: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    confidence: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    sequence_num: Mapped[int] = mapped_column(sa.Integer, nullable=False)


class ActionItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "action_items"

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    transcript_segment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("transcript_segments.id", ondelete="SET NULL"),
        nullable=True,
    )
    text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    assignee_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assignee_name: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)
    due_date: Mapped[date | None] = mapped_column(sa.Date, nullable=True)
    timestamp_start_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    timestamp_end_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    source_quote: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[ExtractedItemStatus] = mapped_column(
        sa.Enum(
            ExtractedItemStatus,
            name="action_item_status",
            native_enum=False,
            create_constraint=True,
        ),
        default=ExtractedItemStatus.DRAFT,
        nullable=False,
    )
    judge_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class Decision(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "decisions"

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    transcript_segment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("transcript_segments.id", ondelete="SET NULL"),
        nullable=True,
    )
    text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    rationale: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    timestamp_start_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    timestamp_end_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    source_quote: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[ExtractedItemStatus] = mapped_column(
        sa.Enum(
            ExtractedItemStatus,
            name="decision_status",
            native_enum=False,
            create_constraint=True,
        ),
        default=ExtractedItemStatus.DRAFT,
        nullable=False,
    )
    judge_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class OpenQuestion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "open_questions"

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    transcript_segment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("transcript_segments.id", ondelete="SET NULL"),
        nullable=True,
    )
    text: Mapped[str] = mapped_column(sa.Text, nullable=False)
    timestamp_start_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    timestamp_end_ms: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    source_quote: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[ExtractedItemStatus] = mapped_column(
        sa.Enum(
            ExtractedItemStatus,
            name="open_question_status",
            native_enum=False,
            create_constraint=True,
        ),
        default=ExtractedItemStatus.DRAFT,
        nullable=False,
    )
    judge_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)


class Embedding(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "embeddings"
    __table_args__ = (
        sa.Index("ix_embeddings_org_meeting", "org_id", "meeting_id"),
        sa.Index(
            "ix_embeddings_vector_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=False,
    )
    transcript_segment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("transcript_segments.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS), nullable=False)
    model_name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
