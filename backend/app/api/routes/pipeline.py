import math
import uuid
from typing import cast

import sqlalchemy as sa
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_client_ip, get_request_id
from app.authz.dependencies import (
    MeetingAccessContext,
    OrgAccessContext,
    require_meeting_permission,
    require_org_permission,
)
from app.authz.permissions import MeetingPermission, OrgPermission
from app.cache.redis import get_redis
from app.config import Settings
from app.db.models.consent import ConsentSource
from app.db.models.meeting import MeetingStatus
from app.db.models.pipeline import (
    ActionItem,
    Decision,
    Embedding,
    LLMUsage,
    MeetingStatusTransition,
    OpenQuestion,
    PipelineJob,
    PipelineStageRun,
    Transcript,
    TranscriptKind,
    TranscriptSegment,
)
from app.db.session import get_db_session
from app.embeddings.factory import build_embedder
from app.embeddings.interface import Embedder
from app.errors import AppError
from app.pipeline.audio import build_normalizer
from app.pipeline.orchestrator import BatchPipelineOrchestrator, PipelineDependencies
from app.pipeline.state_machine import transition_meeting_status
from app.schemas.pipeline import (
    BulkApproveRequest,
    BulkApproveResponse,
    EmbeddingMetaResponse,
    FinalizeResponse,
    ItemEditRequest,
    ItemRejectRequest,
    ItemRevisionResponse,
    JobResponse,
    KappaResponse,
    LLMUsageSummary,
    MeetingItemsResponse,
    MeetingStatusResponse,
    MeetingSummaryResponse,
    StageRunResponse,
    TranscriptResponse,
    TranscriptSegmentResponse,
    TransitionResponse,
    UploadAudioResponse,
    UploadUrlRequest,
    UploadUrlResponse,
    VerifiedItemResponse,
)
from app.security.rate_limit import enforce_rate_limit
from app.services.audit import AuditService
from app.services.consent import ConsentService
from app.services.quotas import QuotaService
from app.services.review import ExtractedModel, ItemType, ReviewService
from app.storage.factory import build_storage
from app.storage.interface import Storage
from app.storage.validation import ALLOWED_AUDIO_EXTENSIONS, validate_audio_upload
from app.worker.tasks import build_pipeline_deps, run_meeting_pipeline

router = APIRouter(prefix="/orgs/{org_id}", tags=["pipeline"])


def get_storage(settings: Settings = Depends(get_app_settings)) -> Storage:
    return build_storage(settings)


def get_embedder(settings: Settings = Depends(get_app_settings)) -> Embedder:
    return build_embedder(settings)


def get_pipeline_dependencies(
    settings: Settings = Depends(get_app_settings),
) -> PipelineDependencies:
    return build_pipeline_deps(settings)


def _to_verified_item(item_type: str, item: ExtractedModel) -> VerifiedItemResponse:
    return VerifiedItemResponse(
        id=item.id,
        item_type=item_type,
        text=item.text,
        redacted_text=item.redacted_text,
        assignee_name=item.assignee_name if isinstance(item, ActionItem) else None,
        due_date=item.due_date if isinstance(item, ActionItem) else None,
        rationale=item.rationale if isinstance(item, Decision) else None,
        segment_ids=list(item.segment_ids or []),
        timestamp_start_ms=item.timestamp_start_ms,
        timestamp_end_ms=item.timestamp_end_ms,
        source_quote=item.source_quote,
        status=item.status,
        prompt_version=item.prompt_version,
        review_verdict=item.review_verdict,
        review_reason=item.review_reason,
        judge_score=item.judge_score,
        judge_faithfulness=item.judge_faithfulness,
        judge_specificity=item.judge_specificity,
        judge_completeness=item.judge_completeness,
        judge_rationale=item.judge_rationale,
        judge_model=item.judge_model,
        judge_prompt_version=item.judge_prompt_version,
        needs_review=item.needs_review,
        revision=item.revision,
        is_finalized=item.is_finalized,
    )


def _validate_item_type(raw: str) -> ItemType:
    if raw not in ("action_item", "decision", "open_question"):
        raise AppError(
            code="INVALID_ITEM_TYPE",
            message=f"Unsupported item type: {raw}",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return cast(ItemType, raw)


@router.post("/meetings/{meeting_id}/upload-url", response_model=UploadUrlResponse)
async def create_upload_url(
    body: UploadUrlRequest,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    storage: Storage = Depends(get_storage),
) -> UploadUrlResponse:
    ext = body.filename.rsplit(".", 1)[-1].lower() if "." in body.filename else ""
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise AppError(
            code="UNSUPPORTED_AUDIO_FORMAT",
            message=f"Unsupported audio extension: {ext or 'none'}",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )
    key = f"meetings/{ctx.meeting.org_id}/{ctx.meeting.id}/original.{ext}"
    url = await storage.presign_put(key, body.content_type, expires_seconds=900)
    return UploadUrlResponse(storage_key=key, upload_url=url, expires_seconds=900)


@router.post(
    "/meetings/{meeting_id}/upload",
    response_model=UploadAudioResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_audio(
    file: UploadFile = File(...),
    sync: bool = Query(default=False),
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    storage: Storage = Depends(get_storage),
    deps: PipelineDependencies = Depends(get_pipeline_dependencies),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> UploadAudioResponse:
    filename = file.filename or "audio.wav"
    if settings.rate_limit_enabled:
        await enforce_rate_limit(
            redis,
            bucket="upload",
            identifier=f"{ctx.meeting.org_id}:{ctx.user.id}",
            limit=settings.rate_limit_upload_per_minute,
        )
    consent_service = ConsentService(session)
    await consent_service.ensure_consent(
        ctx.meeting.org_id,
        ctx.meeting.id,
        source=ConsentSource.UPLOAD,
    )
    data = await file.read()
    ext, content_type = validate_audio_upload(filename, data, settings.max_upload_bytes)

    normalizer = build_normalizer(settings)
    normalized = await normalizer.normalize(data, ext)
    minutes_needed = max(1, math.ceil(normalized.duration_seconds / 60))

    quotas = QuotaService(session, redis, settings)
    await quotas.check_and_consume(
        ctx.meeting.org_id,
        requests=1,
        meeting_minutes=minutes_needed,
        storage_bytes=len(data),
    )

    storage_key = f"meetings/{ctx.meeting.org_id}/{ctx.meeting.id}/original.{ext}"
    await storage.put_bytes(storage_key, data, content_type)

    meeting = ctx.meeting
    meeting.audio_storage_key = storage_key
    meeting.original_filename = filename
    meeting.content_type = content_type
    meeting.audio_size_bytes = len(data)
    meeting.duration_seconds = normalized.duration_seconds

    await transition_meeting_status(
        session,
        meeting,
        MeetingStatus.UPLOADED,
        actor_user_id=ctx.user.id,
        reason="audio_uploaded",
        request_id=request_id,
    )
    audit = AuditService(session)
    await audit.record(
        action="meeting.audio_uploaded",
        resource_type="meeting",
        resource_id=meeting.id,
        org_id=meeting.org_id,
        actor_user_id=ctx.user.id,
        request_id=request_id,
        ip_address=ip_address,
        details={
            "filename": filename,
            "size_bytes": len(data),
            "duration_seconds": normalized.duration_seconds,
            "minutes_charged": minutes_needed,
        },
    )
    await session.commit()

    job_id: uuid.UUID | None = None
    if sync:
        orchestrator = BatchPipelineOrchestrator(session, settings, deps)
        job = await orchestrator.run(meeting.id, actor_user_id=ctx.user.id)
        job_id = job.id
    else:
        run_meeting_pipeline.delay(str(meeting.id), str(ctx.user.id), False, None)

    return UploadAudioResponse(
        meeting_id=meeting.id,
        status=meeting.status,
        storage_key=storage_key,
        duration_seconds=meeting.duration_seconds,
        audio_size_bytes=meeting.audio_size_bytes,
        job_id=job_id,
    )


@router.post("/meetings/{meeting_id}/process", response_model=JobResponse)
async def process_meeting(
    force: bool = Query(default=False),
    sync: bool = Query(default=False),
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
    deps: PipelineDependencies = Depends(get_pipeline_dependencies),
) -> JobResponse:
    if not ctx.meeting.audio_storage_key:
        raise AppError(
            code="AUDIO_NOT_UPLOADED",
            message="Upload meeting audio before starting processing",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if sync:
        orchestrator = BatchPipelineOrchestrator(session, settings, deps)
        job = await orchestrator.run(ctx.meeting.id, actor_user_id=ctx.user.id, force=force)
        return JobResponse.model_validate(job)

    prior_attempts = int(
        (
            await session.execute(
                sa.select(sa.func.count())
                .select_from(PipelineJob)
                .where(PipelineJob.meeting_id == ctx.meeting.id)
            )
        ).scalar_one()
    )
    job = PipelineJob(
        org_id=ctx.meeting.org_id,
        meeting_id=ctx.meeting.id,
        attempt=prior_attempts + 1,
    )
    session.add(job)
    await session.commit()
    run_meeting_pipeline.delay(str(ctx.meeting.id), str(ctx.user.id), force, str(job.id))
    return JobResponse.model_validate(job)


@router.get("/meetings/{meeting_id}/status", response_model=MeetingStatusResponse)
async def get_meeting_status(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.VIEW)),
    session: AsyncSession = Depends(get_db_session),
) -> MeetingStatusResponse:
    meeting = ctx.meeting
    latest_job = (
        await session.execute(
            sa.select(PipelineJob)
            .where(PipelineJob.meeting_id == meeting.id)
            .order_by(PipelineJob.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    stages = list(
        (
            await session.execute(
                sa.select(PipelineStageRun)
                .where(PipelineStageRun.meeting_id == meeting.id)
                .order_by(PipelineStageRun.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    transitions = list(
        (
            await session.execute(
                sa.select(MeetingStatusTransition)
                .where(MeetingStatusTransition.meeting_id == meeting.id)
                .order_by(MeetingStatusTransition.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    usage_row = (
        await session.execute(
            sa.select(
                sa.func.count(LLMUsage.id),
                sa.func.coalesce(sa.func.sum(LLMUsage.prompt_tokens), 0),
                sa.func.coalesce(sa.func.sum(LLMUsage.completion_tokens), 0),
                sa.func.coalesce(sa.func.sum(LLMUsage.cost_usd), 0.0),
            ).where(LLMUsage.meeting_id == meeting.id)
        )
    ).one()
    return MeetingStatusResponse(
        meeting_id=meeting.id,
        status=meeting.status,
        latest_job=JobResponse.model_validate(latest_job) if latest_job else None,
        stages=[StageRunResponse.model_validate(s) for s in stages],
        transitions=[TransitionResponse.model_validate(t) for t in transitions],
        llm_usage=LLMUsageSummary(
            total_calls=int(usage_row[0]),
            total_prompt_tokens=int(usage_row[1]),
            total_completion_tokens=int(usage_row[2]),
            total_cost_usd=round(float(usage_row[3]), 8),
        ),
    )


@router.get("/meetings/{meeting_id}/transcript", response_model=TranscriptResponse)
async def get_meeting_transcript(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.VIEW)),
    session: AsyncSession = Depends(get_db_session),
) -> TranscriptResponse:
    transcript = (
        await session.execute(
            sa.select(Transcript)
            .where(
                Transcript.meeting_id == ctx.meeting.id,
                Transcript.kind == TranscriptKind.BATCH,
            )
            .order_by(Transcript.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if transcript is None:
        transcript = (
            await session.execute(
                sa.select(Transcript)
                .where(
                    Transcript.meeting_id == ctx.meeting.id,
                    Transcript.kind == TranscriptKind.LIVE,
                    Transcript.is_superseded.is_(False),
                )
                .order_by(Transcript.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
    if transcript is None:
        raise AppError(
            code="TRANSCRIPT_NOT_FOUND",
            message="Transcript not available for this meeting",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    segments = list(
        (
            await session.execute(
                sa.select(TranscriptSegment)
                .where(TranscriptSegment.transcript_id == transcript.id)
                .order_by(TranscriptSegment.sequence_num.asc())
            )
        )
        .scalars()
        .all()
    )
    return TranscriptResponse(
        id=transcript.id,
        meeting_id=transcript.meeting_id,
        kind=transcript.kind.value,
        is_superseded=transcript.is_superseded,
        language=transcript.language,
        model_name=transcript.model_name,
        diarization_status=transcript.diarization_status,
        speaker_count=transcript.speaker_count,
        segments=[TranscriptSegmentResponse.model_validate(s) for s in segments],
    )


@router.get("/meetings/{meeting_id}/items", response_model=MeetingItemsResponse)
async def get_meeting_items(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.VIEW)),
    session: AsyncSession = Depends(get_db_session),
) -> MeetingItemsResponse:
    actions = (
        (
            await session.execute(
                sa.select(ActionItem)
                .where(ActionItem.meeting_id == ctx.meeting.id)
                .order_by(ActionItem.timestamp_start_ms.asc())
            )
        )
        .scalars()
        .all()
    )
    decisions = (
        (
            await session.execute(
                sa.select(Decision)
                .where(Decision.meeting_id == ctx.meeting.id)
                .order_by(Decision.timestamp_start_ms.asc())
            )
        )
        .scalars()
        .all()
    )
    questions = (
        (
            await session.execute(
                sa.select(OpenQuestion)
                .where(OpenQuestion.meeting_id == ctx.meeting.id)
                .order_by(OpenQuestion.timestamp_start_ms.asc())
            )
        )
        .scalars()
        .all()
    )
    return MeetingItemsResponse(
        meeting_id=ctx.meeting.id,
        action_items=[_to_verified_item("action_item", item) for item in actions],
        decisions=[_to_verified_item("decision", item) for item in decisions],
        open_questions=[_to_verified_item("open_question", item) for item in questions],
    )


@router.get("/meetings/{meeting_id}/summary", response_model=MeetingSummaryResponse)
async def get_meeting_summary(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.VIEW)),
) -> MeetingSummaryResponse:
    return MeetingSummaryResponse(
        meeting_id=ctx.meeting.id,
        summary=ctx.meeting.summary,
        summary_prompt_version=ctx.meeting.summary_prompt_version,
        overall_sentiment=ctx.meeting.overall_sentiment,
        overall_sentiment_score=ctx.meeting.overall_sentiment_score,
    )


@router.post(
    "/meetings/{meeting_id}/items/{item_type}/{item_id}/approve",
    response_model=VerifiedItemResponse,
)
async def approve_meeting_item(
    item_type: str,
    item_id: uuid.UUID,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    session: AsyncSession = Depends(get_db_session),
    embedder: Embedder = Depends(get_embedder),
    request_id: str | None = Depends(get_request_id),
) -> VerifiedItemResponse:
    validated_type = _validate_item_type(item_type)
    service = ReviewService(session, embedder)
    item = await service.approve_item(
        meeting=ctx.meeting,
        item_type=validated_type,
        item_id=item_id,
        actor=ctx.user,
        request_id=request_id,
    )
    return _to_verified_item(validated_type, item)


@router.post(
    "/meetings/{meeting_id}/items/{item_type}/{item_id}/reject",
    response_model=VerifiedItemResponse,
)
async def reject_meeting_item(
    item_type: str,
    item_id: uuid.UUID,
    body: ItemRejectRequest,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    session: AsyncSession = Depends(get_db_session),
    embedder: Embedder = Depends(get_embedder),
    request_id: str | None = Depends(get_request_id),
) -> VerifiedItemResponse:
    validated_type = _validate_item_type(item_type)
    service = ReviewService(session, embedder)
    item = await service.reject_item(
        meeting=ctx.meeting,
        item_type=validated_type,
        item_id=item_id,
        actor=ctx.user,
        reason=body.reason,
        request_id=request_id,
    )
    return _to_verified_item(validated_type, item)


@router.patch(
    "/meetings/{meeting_id}/items/{item_type}/{item_id}",
    response_model=VerifiedItemResponse,
)
async def edit_meeting_item(
    item_type: str,
    item_id: uuid.UUID,
    body: ItemEditRequest,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    session: AsyncSession = Depends(get_db_session),
    embedder: Embedder = Depends(get_embedder),
    request_id: str | None = Depends(get_request_id),
) -> VerifiedItemResponse:
    validated_type = _validate_item_type(item_type)
    updates = body.model_dump(exclude_unset=True)
    reason = updates.pop("reason", None)
    service = ReviewService(session, embedder)
    item = await service.edit_item(
        meeting=ctx.meeting,
        item_type=validated_type,
        item_id=item_id,
        updates=updates,
        actor=ctx.user,
        reason=reason,
        request_id=request_id,
    )
    return _to_verified_item(validated_type, item)


@router.get(
    "/meetings/{meeting_id}/items/{item_type}/{item_id}/revisions",
    response_model=list[ItemRevisionResponse],
)
async def get_item_revisions(
    item_type: str,
    item_id: uuid.UUID,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.VIEW)),
    session: AsyncSession = Depends(get_db_session),
    embedder: Embedder = Depends(get_embedder),
) -> list[ItemRevisionResponse]:
    validated_type = _validate_item_type(item_type)
    service = ReviewService(session, embedder)
    revisions = await service.list_revisions(ctx.meeting.id, validated_type, item_id)
    return [ItemRevisionResponse.model_validate(r) for r in revisions]


@router.post("/meetings/{meeting_id}/items/bulk-approve", response_model=BulkApproveResponse)
async def bulk_approve_items(
    body: BulkApproveRequest,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    session: AsyncSession = Depends(get_db_session),
    embedder: Embedder = Depends(get_embedder),
    request_id: str | None = Depends(get_request_id),
) -> BulkApproveResponse:
    validated_types: list[ItemType] | None = None
    if body.item_types is not None:
        validated_types = [_validate_item_type(raw) for raw in body.item_types]
    service = ReviewService(session, embedder)
    count = await service.bulk_approve(
        meeting=ctx.meeting,
        actor=ctx.user,
        item_types=validated_types,
        request_id=request_id,
    )
    return BulkApproveResponse(meeting_id=ctx.meeting.id, approved_count=count)


@router.post("/meetings/{meeting_id}/finalize", response_model=FinalizeResponse)
async def finalize_meeting(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
    deps: PipelineDependencies = Depends(get_pipeline_dependencies),
    request_id: str | None = Depends(get_request_id),
) -> FinalizeResponse:
    orchestrator = BatchPipelineOrchestrator(session, settings, deps)
    embeddings_created = await orchestrator.finalize_meeting(
        ctx.meeting,
        actor_user_id=ctx.user.id,
        request_id=request_id,
    )
    return FinalizeResponse(
        meeting_id=ctx.meeting.id,
        status=ctx.meeting.status,
        embeddings_created=embeddings_created,
    )


@router.get("/meetings/{meeting_id}/embeddings", response_model=list[EmbeddingMetaResponse])
async def list_meeting_embeddings(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.VIEW)),
    session: AsyncSession = Depends(get_db_session),
) -> list[EmbeddingMetaResponse]:
    rows = (
        (
            await session.execute(
                sa.select(Embedding)
                .where(Embedding.meeting_id == ctx.meeting.id)
                .order_by(Embedding.start_ms.asc())
            )
        )
        .scalars()
        .all()
    )
    return [EmbeddingMetaResponse.model_validate(row) for row in rows]


@router.get("/metrics/kappa", response_model=KappaResponse)
async def get_org_kappa(
    item_type: str | None = Query(default=None),
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.AUDIT_READ)),
    session: AsyncSession = Depends(get_db_session),
    embedder: Embedder = Depends(get_embedder),
) -> KappaResponse:
    if item_type is not None:
        _validate_item_type(item_type)
    service = ReviewService(session, embedder)
    result = await service.compute_kappa_for_org(ctx.org_id, item_type=item_type)
    return KappaResponse(
        org_id=ctx.org_id,
        item_type=item_type,
        kappa=result.kappa,
        sample_size=result.sample_size,
        observed_agreement=result.observed_agreement,
        expected_agreement=result.expected_agreement,
        reason=result.reason,
    )
