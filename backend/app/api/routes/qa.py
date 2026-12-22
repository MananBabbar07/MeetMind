import uuid

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_client_ip, get_request_id
from app.api.routes.pipeline import get_embedder, get_storage
from app.authz.dependencies import OrgAccessContext, require_org_permission
from app.authz.permissions import OrgPermission
from app.cache.redis import get_redis
from app.config import Settings
from app.db.models.qa import QADelivery, QAMessage
from app.db.session import get_db_session
from app.embeddings.interface import Embedder
from app.errors import AppError
from app.guardrails.pii import build_pii_redactor
from app.llm.factory import build_llm_provider
from app.llm.interface import LLMProvider
from app.schemas.qa import (
    QAAskRequest,
    QACitation,
    QAMessageResponse,
    QASessionDetailResponse,
    QASessionSummaryResponse,
)
from app.security.rate_limit import enforce_rate_limit
from app.services.qa import QAService
from app.storage.interface import Storage
from app.voice.factory import build_voice_client
from app.voice.interface import VoiceClient

router = APIRouter(prefix="/orgs/{org_id}/qa", tags=["qa"])


def get_llm_provider(settings: Settings = Depends(get_app_settings)) -> LLMProvider:
    return build_llm_provider(settings)


def get_voice_client(settings: Settings = Depends(get_app_settings)) -> VoiceClient:
    return build_voice_client(settings)


def _to_message_response(msg: QAMessage, tts_url: str | None) -> QAMessageResponse:
    return QAMessageResponse(
        id=msg.id,
        session_id=msg.session_id,
        question=msg.question,
        question_source=msg.question_source,
        answer=msg.answer,
        insufficient_evidence=msg.insufficient_evidence,
        citations=[QACitation.model_validate(cit) for cit in (msg.citations_json or [])],
        delivery=msg.delivery,
        tts_audio_url=tts_url,
        retrieval_debug=dict(msg.retrieval_debug_json or {}),
        latency_ms=msg.latency_ms,
        created_at=msg.created_at,
    )


def _build_service(
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    embedder: Embedder,
    llm_provider: LLMProvider,
    storage: Storage,
    voice_client: VoiceClient,
) -> QAService:
    return QAService(
        session=session,
        redis=redis,
        settings=settings,
        embedder=embedder,
        llm_provider=llm_provider,
        pii_redactor=build_pii_redactor(settings.pii_backend),
        storage=storage,
        voice_client=voice_client,
    )


@router.post("/ask", response_model=QAMessageResponse)
async def ask_text(
    body: QAAskRequest,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    embedder: Embedder = Depends(get_embedder),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    storage: Storage = Depends(get_storage),
    voice_client: VoiceClient = Depends(get_voice_client),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> QAMessageResponse:
    if settings.rate_limit_enabled:
        await enforce_rate_limit(
            redis,
            bucket="qa",
            identifier=f"{ctx.org_id}:{ctx.user.id}",
            limit=settings.rate_limit_qa_per_minute,
        )
    service = _build_service(
        session, redis, settings, embedder, llm_provider, storage, voice_client
    )
    msg, tts_url = await service.ask(
        org_id=ctx.org_id,
        org_role=ctx.membership.role,
        user=ctx.user,
        req=body,
        request_id=request_id,
        ip_address=ip_address,
    )
    return _to_message_response(msg, tts_url)


@router.post("/ask/voice", response_model=QAMessageResponse)
async def ask_voice(
    file: UploadFile = File(...),
    delivery: QADelivery = Form(default=QADelivery.SPEECH),
    session_id: uuid.UUID | None = Form(default=None),
    include_drafts: bool = Form(default=False),
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    embedder: Embedder = Depends(get_embedder),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    storage: Storage = Depends(get_storage),
    voice_client: VoiceClient = Depends(get_voice_client),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> QAMessageResponse:
    audio_bytes = await file.read()
    if not audio_bytes:
        raise AppError(
            code="EMPTY_AUDIO_UPLOAD",
            message="Uploaded voice question audio is empty",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    service = _build_service(
        session, redis, settings, embedder, llm_provider, storage, voice_client
    )
    msg, tts_url = await service.ask_voice(
        org_id=ctx.org_id,
        org_role=ctx.membership.role,
        user=ctx.user,
        audio_bytes=audio_bytes,
        filename=file.filename or "question.wav",
        delivery=delivery,
        session_id=session_id,
        include_drafts=include_drafts,
        request_id=request_id,
        ip_address=ip_address,
    )
    return _to_message_response(msg, tts_url)


@router.get("/tts/{cache_id}")
async def get_tts_audio(
    cache_id: str,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_READ)),
    storage: Storage = Depends(get_storage),
) -> Response:
    if "/" in cache_id or ".." in cache_id or not cache_id.endswith(".wav"):
        raise AppError(
            code="INVALID_TTS_KEY",
            message="Invalid TTS cache identifier",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    wav_bytes = await storage.get_bytes(f"tts_cache/{ctx.org_id}/{cache_id}")
    return Response(content=wav_bytes, media_type="audio/wav")


@router.get("/sessions", response_model=list[QASessionSummaryResponse])
async def list_qa_sessions(
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    embedder: Embedder = Depends(get_embedder),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    storage: Storage = Depends(get_storage),
    voice_client: VoiceClient = Depends(get_voice_client),
) -> list[QASessionSummaryResponse]:
    service = _build_service(
        session, redis, settings, embedder, llm_provider, storage, voice_client
    )
    sessions = await service.list_sessions(ctx.org_id, ctx.user.id)
    return [QASessionSummaryResponse.model_validate(s) for s in sessions]


@router.get("/sessions/{session_id}", response_model=QASessionDetailResponse)
async def get_qa_session(
    session_id: uuid.UUID,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    embedder: Embedder = Depends(get_embedder),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    storage: Storage = Depends(get_storage),
    voice_client: VoiceClient = Depends(get_voice_client),
) -> QASessionDetailResponse:
    service = _build_service(
        session, redis, settings, embedder, llm_provider, storage, voice_client
    )
    qa_session, messages = await service.get_session_messages(ctx.org_id, ctx.user.id, session_id)
    return QASessionDetailResponse(
        session=QASessionSummaryResponse.model_validate(qa_session),
        messages=[
            _to_message_response(
                m,
                (
                    f"{settings.api_v1_prefix}/orgs/{ctx.org_id}/qa/tts/"
                    f"{m.tts_storage_key.rsplit('/', 1)[-1]}"
                    if m.tts_storage_key
                    else None
                ),
            )
            for m in messages
        ],
    )


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_qa_session(
    session_id: uuid.UUID,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    embedder: Embedder = Depends(get_embedder),
    llm_provider: LLMProvider = Depends(get_llm_provider),
    storage: Storage = Depends(get_storage),
    voice_client: VoiceClient = Depends(get_voice_client),
) -> Response:
    service = _build_service(
        session, redis, settings, embedder, llm_provider, storage, voice_client
    )
    await service.delete_session(ctx.org_id, ctx.user.id, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
