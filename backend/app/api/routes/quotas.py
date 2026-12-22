from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_client_ip, get_request_id
from app.authz.dependencies import OrgAccessContext, require_org_permission
from app.authz.permissions import OrgPermission
from app.cache.redis import get_redis
from app.config import Settings
from app.db.session import get_db_session
from app.schemas.quota import (
    FlushUsageResponse,
    QuotaResponse,
    QuotaUpdateRequest,
    UsageSummaryResponse,
)
from app.services.audit import AuditService
from app.services.quotas import QuotaService

router = APIRouter(prefix="/orgs/{org_id}", tags=["quotas"])


@router.get("/quota", response_model=QuotaResponse)
async def get_quota(
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.QUOTA_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> QuotaResponse:
    service = QuotaService(session, redis, settings)
    quota = await service.get_quota(ctx.org_id)
    return QuotaResponse.model_validate(quota)


@router.patch("/quota", response_model=QuotaResponse)
async def update_quota(
    body: QuotaUpdateRequest,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.QUOTA_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> QuotaResponse:
    service = QuotaService(session, redis, settings)
    audit = AuditService(session)
    quota = await service.update_quota(
        ctx.org_id,
        max_meeting_minutes=body.max_meeting_minutes,
        max_storage_bytes=body.max_storage_bytes,
        max_requests=body.max_requests,
        max_voice_seconds=body.max_voice_seconds,
    )
    await audit.record(
        action="quota.updated",
        resource_type="org_quota",
        resource_id=quota.id,
        org_id=ctx.org_id,
        actor_user_id=ctx.user.id,
        request_id=request_id,
        ip_address=ip_address,
        details=body.model_dump(exclude_unset=True),
    )
    await session.commit()
    return QuotaResponse.model_validate(quota)


@router.get("/usage", response_model=UsageSummaryResponse)
async def get_usage(
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.QUOTA_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> UsageSummaryResponse:
    service = QuotaService(session, redis, settings)
    snapshot = await service.get_usage_snapshot(ctx.org_id)
    return UsageSummaryResponse(
        org_id=snapshot.org_id,
        period_date=snapshot.period_date,
        meeting_minutes_used=snapshot.meeting_minutes_used,
        meeting_minutes_limit=snapshot.meeting_minutes_limit,
        storage_bytes_used=snapshot.storage_bytes_used,
        storage_bytes_limit=snapshot.storage_bytes_limit,
        requests_used_today=snapshot.requests_used_today,
        requests_limit=snapshot.requests_limit,
        voice_seconds_used=snapshot.voice_seconds_used,
        voice_seconds_limit=snapshot.voice_seconds_limit,
        pending_redis_meeting_minutes=snapshot.pending_redis_meeting_minutes,
        pending_redis_storage_bytes=snapshot.pending_redis_storage_bytes,
        pending_redis_requests=snapshot.pending_redis_requests,
        pending_redis_voice_seconds=snapshot.pending_redis_voice_seconds,
    )


@router.post("/usage/flush", response_model=FlushUsageResponse)
async def flush_usage(
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.QUOTA_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> FlushUsageResponse:
    service = QuotaService(session, redis, settings)
    flushed = await service.flush_org(ctx.org_id)
    await session.commit()
    return FlushUsageResponse(org_id=ctx.org_id, flushed_buckets=flushed)
