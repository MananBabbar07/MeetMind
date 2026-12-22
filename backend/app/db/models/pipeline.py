import enum
import uuid
from datetime import date, datetime
from typing import Any

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum_type

EMBEDDING_DIMENSIONS = 384


class TranscriptKind(enum.StrEnum):
    LIVE = "live"
    BATCH = "batch"


class DiarizationStatus(enum.StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    SKIPPED_NO_TOKEN = "skipped_no_token"
    FAILED_FALLBACK = "failed_fallback"


class ExtractedItemStatus(enum.StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    RESOLVED = "resolved"


class ReviewVerdict(enum.StrEnum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    UNSUPPORTED = "unsupported"


class PipelineJobStatus(enum.StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class StageStatus(enum.StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class HumanVerdict(enum.StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"


class JudgeVerdict(enum.StrEnum):
    PASS = "pass"
    FAIL = "fail"


class ExtractedVerificationMixin:
    segment_ids: Mapped[list[str]] = mapped_column(
        JSONB, default=list, server_default=sa.text("'[]'::jsonb"), nullable=False
    )
    redacted_text: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    redacted_source_quote: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    review_verdict: Mapped[ReviewVerdict | None] = mapped_column(
        str_enum_type(ReviewVerdict, "review_verdict"),
        nullable=True,
    )
    review_reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    judge_faithfulness: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    judge_specificity: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    judge_completeness: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    judge_rationale: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    judge_model: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    judge_prompt_version: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    needs_review: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    revision: Mapped[int] = mapped_column(sa.Integer, default=1, server_default="1", nullable=False)
    is_finalized: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class Transcript(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "transcripts"

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    kind: Mapped[TranscriptKind] = mapped_column(
        str_enum_type(TranscriptKind, "transcript_kind"),
        nullable=False,
    )
    language: Mapped[str | None] = mapped_column(sa.String(16), nullable=True)
    model_name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    diarization_status: Mapped[DiarizationStatus] = mapped_column(
        str_enum_type(DiarizationStatus, "diarization_status"),
        default=DiarizationStatus.PENDING,
        server_default=DiarizationStatus.PENDING.value,
        nullable=False,
    )
    speaker_count: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    word_error_rate: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    is_superseded: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )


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
    words_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    sequence_num: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    is_quarantined: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    quarantine_reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    sentiment_label: Mapped[str | None] = mapped_column(sa.String(32), nullable=True)
    sentiment_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)


class ActionItem(UUIDPrimaryKeyMixin, TimestampMixin, ExtractedVerificationMixin, Base):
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
        str_enum_type(ExtractedItemStatus, "action_item_status"),
        default=ExtractedItemStatus.DRAFT,
        nullable=False,
    )
    judge_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(sa.Float, nullable=True)


class Decision(UUIDPrimaryKeyMixin, TimestampMixin, ExtractedVerificationMixin, Base):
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
        str_enum_type(ExtractedItemStatus, "decision_status"),
        default=ExtractedItemStatus.DRAFT,
        nullable=False,
    )
    judge_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)


class OpenQuestion(UUIDPrimaryKeyMixin, TimestampMixin, ExtractedVerificationMixin, Base):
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
        str_enum_type(ExtractedItemStatus, "open_question_status"),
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
        sa.Index(
            "ix_embeddings_search_vector_gin",
            "search_vector",
            postgresql_using="gin",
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
    start_ms: Mapped[int] = mapped_column(sa.Integer, default=0, server_default="0", nullable=False)
    end_ms: Mapped[int] = mapped_column(sa.Integer, default=0, server_default="0", nullable=False)
    speaker_label: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS), nullable=False)
    search_vector: Mapped[object] = mapped_column(
        TSVECTOR,
        sa.Computed("to_tsvector('english', content)", persisted=True),
        nullable=True,
    )
    model_name: Mapped[str] = mapped_column(sa.String(128), nullable=False)


class PipelineJob(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "pipeline_jobs"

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
    status: Mapped[PipelineJobStatus] = mapped_column(
        str_enum_type(PipelineJobStatus, "pipeline_job_status"),
        default=PipelineJobStatus.PENDING,
        nullable=False,
    )
    current_stage: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    attempt: Mapped[int] = mapped_column(sa.Integer, default=1, server_default="1", nullable=False)
    error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class PipelineStageRun(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "pipeline_stage_runs"
    __table_args__ = (
        sa.Index("ix_pipeline_stage_runs_meeting_stage", "meeting_id", "stage", "status"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("pipeline_jobs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    stage: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    status: Mapped[StageStatus] = mapped_column(
        str_enum_type(StageStatus, "pipeline_stage_status"),
        default=StageStatus.PENDING,
        nullable=False,
    )
    attempt: Mapped[int] = mapped_column(sa.Integer, default=1, server_default="1", nullable=False)
    duration_ms: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=sa.text("'{}'::jsonb"), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class MeetingStatusTransition(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "meeting_status_transitions"

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    from_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    to_status: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)


class PIIMapping(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "pii_mappings"
    __table_args__ = (sa.UniqueConstraint("meeting_id", "placeholder"),)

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
    placeholder: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    entity_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    ciphertext: Mapped[str] = mapped_column(sa.Text, nullable=False)
    nonce: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    wrapped_dek: Mapped[str] = mapped_column(sa.Text, nullable=False)
    key_id: Mapped[str] = mapped_column(sa.String(64), nullable=False)


class ItemRevision(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "item_revisions"
    __table_args__ = (sa.Index("ix_item_revisions_item", "item_type", "item_id"),)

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
    item_type: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    revision: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    previous_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    new_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    edited_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(sa.Text, nullable=True)


class HumanLabel(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "human_labels"
    __table_args__ = (sa.Index("ix_human_labels_org_item_type", "org_id", "item_type"),)

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    item_type: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    judge_verdict: Mapped[JudgeVerdict] = mapped_column(
        str_enum_type(JudgeVerdict, "judge_verdict"),
        nullable=False,
    )
    judge_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    human_verdict: Mapped[HumanVerdict] = mapped_column(
        str_enum_type(HumanVerdict, "human_verdict"),
        nullable=False,
    )
    labeled_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class LLMUsage(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "llm_usage"
    __table_args__ = (sa.Index("ix_llm_usage_org_meeting", "org_id", "meeting_id"),)

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        nullable=True,
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("pipeline_jobs.id", ondelete="SET NULL"),
        nullable=True,
    )
    agent_name: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    provider: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    model: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    completion_tokens: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    cost_usd: Mapped[float] = mapped_column(
        sa.Float, default=0.0, server_default="0", nullable=False
    )
    latency_ms: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
