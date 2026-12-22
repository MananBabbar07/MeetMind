import uuid
from datetime import date

from pydantic import BaseModel, Field

from app.schemas.common import TimestampedModel


class QuotaUpdateRequest(BaseModel):
    max_meeting_minutes: int | None = Field(default=None, gt=0)
    max_storage_bytes: int | None = Field(default=None, gt=0)
    max_requests: int | None = Field(default=None, gt=0)
    max_voice_seconds: int | None = Field(default=None, gt=0)


class QuotaResponse(TimestampedModel):
    org_id: uuid.UUID
    max_meeting_minutes: int
    max_storage_bytes: int
    max_requests: int
    max_voice_seconds: int


class UsageSummaryResponse(BaseModel):
    org_id: uuid.UUID
    period_date: date
    meeting_minutes_used: int
    meeting_minutes_limit: int
    storage_bytes_used: int
    storage_bytes_limit: int
    requests_used_today: int
    requests_limit: int
    voice_seconds_used: int
    voice_seconds_limit: int
    pending_redis_meeting_minutes: int
    pending_redis_storage_bytes: int
    pending_redis_requests: int
    pending_redis_voice_seconds: int


class FlushUsageResponse(BaseModel):
    org_id: uuid.UUID
    flushed_buckets: int
