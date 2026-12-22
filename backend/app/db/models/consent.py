import enum
import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import CreatedAtMixin, UUIDPrimaryKeyMixin, str_enum_type


class ConsentSource(enum.StrEnum):
    UPLOAD = "upload"
    LIVE = "live"


class ConsentRecord(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "consent_records"
    __table_args__ = (sa.Index("ix_consent_records_meeting_user", "meeting_id", "user_id"),)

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
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    acknowledged_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    notice_version: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    source: Mapped[ConsentSource] = mapped_column(
        str_enum_type(ConsentSource, "consent_source"),
        nullable=False,
    )
