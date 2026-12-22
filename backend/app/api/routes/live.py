from fastapi import APIRouter, Depends, WebSocket
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings
from app.api.routes.pipeline import get_pipeline_dependencies, get_storage
from app.cache.redis import get_redis
from app.config import Settings
from app.db.session import get_db_session
from app.live.gateway import LiveGateway
from app.live.transcriber import LiveTranscriber, build_live_transcriber
from app.pipeline.orchestrator import PipelineDependencies
from app.storage.interface import Storage

router = APIRouter(prefix="/live", tags=["live"])


def get_live_transcriber(settings: Settings = Depends(get_app_settings)) -> LiveTranscriber:
    return build_live_transcriber(settings)


@router.websocket("/ws")
async def live_websocket(
    websocket: WebSocket,
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    storage: Storage = Depends(get_storage),
    transcriber: LiveTranscriber = Depends(get_live_transcriber),
    deps: PipelineDependencies = Depends(get_pipeline_dependencies),
) -> None:
    gateway = LiveGateway(
        websocket=websocket,
        session=session,
        redis=redis,
        settings=settings,
        storage=storage,
        transcriber=transcriber,
        pipeline_deps=deps,
        sync_handoff=(settings.environment == "test"),
    )
    await gateway.handle()
