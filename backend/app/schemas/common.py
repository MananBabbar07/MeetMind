from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str | None = None
    details: Any = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str


class ReadinessResponse(BaseModel):
    status: str
    database: str
    redis: str


class MessageResponse(BaseModel):
    message: str


class PageMeta(BaseModel):
    total: int
    limit: int
    offset: int


class TimestampedModel(ORMModel):
    created_at: datetime
    updated_at: datetime
