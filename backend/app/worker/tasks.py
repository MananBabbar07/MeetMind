import asyncio
import uuid

from app.cache.redis import create_redis_client
from app.config import Settings, get_settings
from app.db.session import dispose_engine, get_session_factory
from app.embeddings.factory import build_embedder
from app.guardrails.pii import build_pii_redactor
from app.llm.factory import build_judge_llm_provider, build_llm_provider
from app.pipeline.audio import build_normalizer
from app.pipeline.diarize import build_diarizer
from app.pipeline.orchestrator import BatchPipelineOrchestrator, PipelineDependencies
from app.pipeline.transcribe import build_transcriber
from app.services.quotas import QuotaService
from app.services.retention import purge_expired_audio
from app.storage.factory import build_storage
from app.worker.celery_app import celery_app


def build_pipeline_deps(settings: Settings) -> PipelineDependencies:
    return PipelineDependencies(
        storage=build_storage(settings),
        normalizer=build_normalizer(settings),
        transcriber=build_transcriber(settings),
        diarizer=build_diarizer(settings),
        pii_redactor=build_pii_redactor(settings.pii_backend),
        llm_provider=build_llm_provider(settings),
        judge_llm_provider=build_judge_llm_provider(settings),
        embedder=build_embedder(settings),
    )


@celery_app.task(name="app.worker.tasks.ping")
def ping() -> str:
    return "pong"


async def _flush_all() -> dict[str, int]:
    settings = get_settings()
    redis = create_redis_client(settings.redis_url)
    try:
        factory = get_session_factory()
        async with factory() as session:
            service = QuotaService(session=session, redis=redis, settings=settings)
            flushed = await service.flush_all_dirty()
            await session.commit()
            return {"flushed_orgs": flushed}
    finally:
        await redis.aclose()
        await dispose_engine()


@celery_app.task(name="app.worker.tasks.flush_usage_counters")
def flush_usage_counters() -> dict[str, int]:
    return asyncio.run(_flush_all())


async def _purge_audio_async() -> dict[str, int]:
    settings = get_settings()
    storage = build_storage(settings)
    factory = get_session_factory()
    try:
        async with factory() as session:
            result = await purge_expired_audio(session, storage)
            await session.commit()
            return result
    finally:
        await dispose_engine()


@celery_app.task(name="app.worker.tasks.purge_expired_audio_task")
def purge_expired_audio_task() -> dict[str, int]:
    return asyncio.run(_purge_audio_async())


async def _run_pipeline_async(
    meeting_id: str,
    actor_user_id: str | None,
    force: bool,
    job_id: str | None,
) -> dict[str, str]:
    settings = get_settings()
    deps = build_pipeline_deps(settings)
    factory = get_session_factory()
    try:
        async with factory() as session:
            orchestrator = BatchPipelineOrchestrator(session, settings, deps)
            job = await orchestrator.run(
                uuid.UUID(meeting_id),
                actor_user_id=uuid.UUID(actor_user_id) if actor_user_id else None,
                force=force,
                job_id=uuid.UUID(job_id) if job_id else None,
            )
            return {"job_id": str(job.id), "status": job.status.value}
    finally:
        await dispose_engine()


@celery_app.task(name="app.worker.tasks.run_meeting_pipeline", queue="ml")
def run_meeting_pipeline(
    meeting_id: str,
    actor_user_id: str | None = None,
    force: bool = False,
    job_id: str | None = None,
) -> dict[str, str]:
    return asyncio.run(_run_pipeline_async(meeting_id, actor_user_id, force, job_id))
