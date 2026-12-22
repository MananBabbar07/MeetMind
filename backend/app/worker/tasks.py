import asyncio

from app.cache.redis import create_redis_client
from app.config import get_settings
from app.db.session import dispose_engine, get_session_factory
from app.services.quotas import QuotaService
from app.worker.celery_app import celery_app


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
