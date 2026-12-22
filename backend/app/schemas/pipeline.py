import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.db.models.meeting import MeetingStatus
from app.db.models.pipeline import (
    DiarizationStatus,
    ExtractedItemStatus,
    PipelineJobStatus,
    ReviewVerdict,
    StageStatus,
)
from app.schemas.common import ORMModel, TimestampedModel


class UploadUrlRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(default="audio/wav", max_length=128)


class UploadUrlResponse(BaseModel):
    storage_key: str
    upload_url: str
    expires_seconds: int


class UploadAudioResponse(BaseModel):
    meeting_id: uuid.UUID
    status: MeetingStatus
    storage_key: str
    duration_seconds: int
    audio_size_bytes: int
    job_id: uuid.UUID | None = None


class StageRunResponse(ORMModel):
    id: uuid.UUID
    stage: str
    status: StageStatus
    attempt: int
    duration_ms: int
    error_message: str | None
    metadata_json: dict[str, Any]
    started_at: datetime | None
    completed_at: datetime | None


class JobResponse(TimestampedModel):
    id: uuid.UUID
    status: PipelineJobStatus
    current_stage: str | None
    attempt: int
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None


class TransitionResponse(ORMModel):
    id: uuid.UUID
    from_status: str
    to_status: str
    actor_user_id: uuid.UUID | None
    reason: str | None
    created_at: datetime


class LLMUsageSummary(BaseModel):
    total_calls: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cost_usd: float


class MeetingStatusResponse(BaseModel):
    meeting_id: uuid.UUID
    status: MeetingStatus
    latest_job: JobResponse | None
    stages: list[StageRunResponse]
    transitions: list[TransitionResponse]
    llm_usage: LLMUsageSummary


class TranscriptSegmentResponse(ORMModel):
    id: uuid.UUID
    speaker_label: str
    start_ms: int
    end_ms: int
    text: str
    redacted_text: str | None
    confidence: float | None
    sequence_num: int
    is_quarantined: bool
    quarantine_reason: str | None
    sentiment_label: str | None
    sentiment_score: float | None


class TranscriptResponse(BaseModel):
    id: uuid.UUID
    meeting_id: uuid.UUID
    kind: str = "batch"
    is_superseded: bool = False
    language: str | None
    model_name: str
    diarization_status: DiarizationStatus
    speaker_count: int
    segments: list[TranscriptSegmentResponse]


class VerifiedItemResponse(BaseModel):
    id: uuid.UUID
    item_type: str
    text: str
    redacted_text: str | None
    assignee_name: str | None = None
    due_date: date | None = None
    rationale: str | None = None
    segment_ids: list[str]
    timestamp_start_ms: int
    timestamp_end_ms: int
    source_quote: str
    status: ExtractedItemStatus
    prompt_version: str | None
    review_verdict: ReviewVerdict | None
    review_reason: str | None
    judge_score: float | None
    judge_faithfulness: float | None
    judge_specificity: float | None
    judge_completeness: float | None
    judge_rationale: str | None
    judge_model: str | None
    judge_prompt_version: str | None
    needs_review: bool
    revision: int
    is_finalized: bool


class MeetingItemsResponse(BaseModel):
    meeting_id: uuid.UUID
    action_items: list[VerifiedItemResponse]
    decisions: list[VerifiedItemResponse]
    open_questions: list[VerifiedItemResponse]


class MeetingSummaryResponse(BaseModel):
    meeting_id: uuid.UUID
    summary: str | None
    summary_prompt_version: str | None
    overall_sentiment: str | None
    overall_sentiment_score: float | None


class ItemEditRequest(BaseModel):
    text: str | None = Field(default=None, min_length=1)
    assignee_name: str | None = None
    due_date: date | None = None
    rationale: str | None = None
    reason: str | None = None


class ItemRejectRequest(BaseModel):
    reason: str | None = None


class BulkApproveRequest(BaseModel):
    item_types: list[str] | None = None


class BulkApproveResponse(BaseModel):
    meeting_id: uuid.UUID
    approved_count: int


class ItemRevisionResponse(ORMModel):
    id: uuid.UUID
    item_type: str
    item_id: uuid.UUID
    revision: int
    previous_payload: dict[str, Any]
    new_payload: dict[str, Any]
    edited_by: uuid.UUID | None
    reason: str | None
    created_at: datetime


class FinalizeResponse(BaseModel):
    meeting_id: uuid.UUID
    status: MeetingStatus
    embeddings_created: int


class EmbeddingMetaResponse(ORMModel):
    id: uuid.UUID
    org_id: uuid.UUID
    meeting_id: uuid.UUID
    transcript_segment_id: uuid.UUID | None
    source_type: str
    source_id: uuid.UUID
    content: str
    start_ms: int
    end_ms: int
    speaker_label: str | None
    model_name: str


class KappaResponse(BaseModel):
    org_id: uuid.UUID
    item_type: str | None
    kappa: float | None
    sample_size: int
    observed_agreement: float | None
    expected_agreement: float | None
    reason: str | None
