import enum
import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import CreatedAtMixin, TimestampMixin, UUIDPrimaryKeyMixin, str_enum_type


class MeetingStatus(enum.StrEnum):
    CREATED = "created"
    UPLOADED = "uploaded"
    TRANSCRIBING = "transcribing"
    DIARIZING = "diarizing"
    ANALYZING = "analyzing"
    REVIEWING = "reviewing"
    AWAITING_APPROVAL = "awaiting_approval"
    FINALIZED = "finalized"
    FAILED = "failed"


class MeetingRole(enum.StrEnum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class Meeting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "meetings"

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(sa.String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    status: Mapped[MeetingStatus] = mapped_column(
        str_enum_type(MeetingStatus, "meeting_status"),
        default=MeetingStatus.CREATED,
        nullable=False,
    )
    duration_seconds: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    audio_size_bytes: Mapped[int] = mapped_column(
        sa.BigInteger, default=0, server_default="0", nullable=False
    )
    audio_storage_key: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)
    normalized_audio_storage_key: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)
    original_filename: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    content_type: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    summary: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    summary_prompt_version: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    overall_sentiment: Mapped[str | None] = mapped_column(sa.String(32), nullable=True)
    overall_sentiment_score: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    consent_recorded: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    audio_purged: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    audio_purged_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    transcript_purged: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    transcript_purged_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )


class MeetingParticipant(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "meeting_participants"

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    display_name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(sa.String(320), nullable=True)
    speaker_label: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    consent_given: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, server_default=sa.false(), nullable=False
    )
    joined_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class MeetingPermissionGrant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "meeting_permissions"
    __table_args__ = (sa.UniqueConstraint("meeting_id", "user_id"),)

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("meetings.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[MeetingRole] = mapped_column(
        str_enum_type(MeetingRole, "meeting_role"),
        nullable=False,
    )
    granted_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
