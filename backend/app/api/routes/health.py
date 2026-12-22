import sqlalchemy as sa
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings
from app.cache.redis import get_redis
from app.config import Settings
from app.db.session import get_db_session
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=HealthResponse)
async def liveness(settings: Settings = Depends(get_app_settings)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        environment=settings.environment,
    )


@router.get("/ready", response_model=ReadinessResponse)
async def readiness(
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
) -> ReadinessResponse | JSONResponse:
    db_status = "ok"
    redis_status = "ok"

    try:
        await session.execute(sa.text("SELECT 1"))
    except Exception:
        db_status = "error"

    try:
        await redis.ping()  # type: ignore[misc]
    except Exception:
        redis_status = "error"

    overall = "ok" if db_status == "ok" and redis_status == "ok" else "degraded"
    payload = ReadinessResponse(status=overall, database=db_status, redis=redis_status)
    if overall != "ok":
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
        )
    return payload
