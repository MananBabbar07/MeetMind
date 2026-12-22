import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.db.models.qa import QADelivery, QAQuestionSource
from app.schemas.common import TimestampedModel


class QACitation(BaseModel):
    meeting_id: str
    chunk_id: str
    start_ms: int
    end_ms: int
    speaker: str | None = None


class QAAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: uuid.UUID | None = None
    delivery: QADelivery = QADelivery.TEXT
    include_drafts: bool = False
    meeting_ids: list[uuid.UUID] | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    speaker: str | None = None


class QAMessageResponse(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    question: str
    question_source: QAQuestionSource
    answer: str
    insufficient_evidence: bool
    citations: list[QACitation]
    delivery: QADelivery
    tts_audio_url: str | None = None
    retrieval_debug: dict[str, Any]
    latency_ms: int
    created_at: datetime


class QASessionSummaryResponse(TimestampedModel):
    id: uuid.UUID
    org_id: uuid.UUID
    user_id: uuid.UUID
    title: str | None


class QASessionDetailResponse(BaseModel):
    session: QASessionSummaryResponse
    messages: list[QAMessageResponse]
