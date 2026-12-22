import uuid
from datetime import date

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class OrgQuota(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "org_quotas"

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    max_meeting_minutes: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    max_storage_bytes: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    max_requests: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    max_voice_seconds: Mapped[int] = mapped_column(
        sa.Integer, default=36000, server_default="36000", nullable=False
    )
    max_live_minutes: Mapped[int] = mapped_column(
        sa.Integer, default=300, server_default="300", nullable=False
    )
    max_concurrent_live_sessions: Mapped[int] = mapped_column(
        sa.Integer, default=10, server_default="10", nullable=False
    )


class OrgUsage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "org_usage"
    __table_args__ = (sa.UniqueConstraint("org_id", "period_date"),)

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    period_date: Mapped[date] = mapped_column(sa.Date, nullable=False)
    meeting_minutes_used: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    storage_bytes_used: Mapped[int] = mapped_column(
        sa.BigInteger, default=0, server_default="0", nullable=False
    )
    requests_used: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    voice_seconds_used: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
    live_minutes_used: Mapped[int] = mapped_column(
        sa.Integer, default=0, server_default="0", nullable=False
    )
