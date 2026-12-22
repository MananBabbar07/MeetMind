import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.db.models.consent import ConsentSource
from app.db.models.meeting import MeetingRole, MeetingStatus
from app.schemas.common import TimestampedModel


class MeetingCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    duration_seconds: int = Field(default=0, ge=0)
    audio_size_bytes: int = Field(default=0, ge=0)
    consent_recorded: bool = False
    scheduled_at: datetime | None = None


class MeetingUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    status: MeetingStatus | None = None
    duration_seconds: int | None = Field(default=None, ge=0)
    audio_size_bytes: int | None = Field(default=None, ge=0)
    consent_recorded: bool | None = None
    scheduled_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None


class MeetingResponse(TimestampedModel):
    id: uuid.UUID
    org_id: uuid.UUID
    created_by: uuid.UUID
    title: str
    description: str | None
    status: MeetingStatus
    duration_seconds: int
    audio_size_bytes: int
    audio_storage_key: str | None
    audio_purged: bool = False
    audio_purged_at: datetime | None = None
    transcript_purged: bool = False
    consent_recorded: bool
    scheduled_at: datetime | None
    started_at: datetime | None
    ended_at: datetime | None


class MeetingPermissionUpsertRequest(BaseModel):
    user_id: uuid.UUID
    role: MeetingRole


class MeetingPermissionResponse(TimestampedModel):
    id: uuid.UUID
    meeting_id: uuid.UUID
    user_id: uuid.UUID
    role: MeetingRole
    granted_by: uuid.UUID


class ConsentRecordRequest(BaseModel):
    notice_version: str = Field(min_length=1, max_length=64)
    source: ConsentSource = ConsentSource.UPLOAD


class ConsentRecordResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    meeting_id: uuid.UUID
    user_id: uuid.UUID
    acknowledged_at: datetime
    notice_version: str
    source: ConsentSource

    model_config = {"from_attributes": True}
