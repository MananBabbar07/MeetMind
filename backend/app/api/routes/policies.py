from fastapi import APIRouter, Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_client_ip, get_request_id
from app.authz.dependencies import OrgAccessContext, require_org_permission
from app.authz.permissions import OrgPermission
from app.cache.redis import get_redis
from app.config import Settings
from app.db.session import get_db_session
from app.schemas.policy import OrgPolicyResponse, OrgPolicyUpdateRequest
from app.services.orgs import OrgService

router = APIRouter(prefix="/orgs/{org_id}/policy", tags=["policy"])


@router.get("", response_model=OrgPolicyResponse)
async def get_policy(
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.POLICY_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> OrgPolicyResponse:
    service = OrgService(session, redis, settings)
    policy = await service.get_policy(ctx.org_id)
    return OrgPolicyResponse.model_validate(policy)


@router.patch("", response_model=OrgPolicyResponse)
async def update_policy(
    body: OrgPolicyUpdateRequest,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.POLICY_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> OrgPolicyResponse:
    service = OrgService(session, redis, settings)
    policy = await service.update_policy(
        org_id=ctx.org_id,
        updates=body.model_dump(exclude_unset=True),
        actor=ctx.user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return OrgPolicyResponse.model_validate(policy)
