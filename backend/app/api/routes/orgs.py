import uuid

from fastapi import APIRouter, Depends, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    get_app_settings,
    get_client_ip,
    get_current_user,
    get_request_id,
)
from app.authz.dependencies import OrgAccessContext, require_org_permission
from app.authz.permissions import OrgPermission
from app.cache.redis import get_redis
from app.config import Settings
from app.db.models.user import User
from app.db.session import get_db_session
from app.email.factory import build_email_sender
from app.schemas.org import (
    AcceptInvitationRequest,
    InvitationResponse,
    InviteMemberRequest,
    OrgCreateRequest,
    OrgMemberResponse,
    OrgResponse,
    OrgUpdateRequest,
    UpdateMemberRoleRequest,
)
from app.services.orgs import OrgService

router = APIRouter(prefix="/orgs", tags=["orgs"])


@router.post("", response_model=OrgResponse, status_code=status.HTTP_201_CREATED)
async def create_org(
    body: OrgCreateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> OrgResponse:
    service = OrgService(session, redis, settings)
    org = await service.create_org(
        name=body.name,
        slug=body.slug,
        creator=user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return OrgResponse.model_validate(org)


@router.get("", response_model=list[OrgResponse])
async def list_orgs(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> list[OrgResponse]:
    service = OrgService(session, redis, settings)
    orgs = await service.list_user_orgs(user.id)
    return [OrgResponse.model_validate(org) for org in orgs]


@router.post(
    "/invitations/accept",
    response_model=OrgMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
async def accept_invitation(
    body: AcceptInvitationRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> OrgMemberResponse:
    service = OrgService(session, redis, settings)
    membership = await service.accept_invitation(
        raw_token=body.token,
        user=user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return OrgMemberResponse(
        id=membership.id,
        org_id=membership.org_id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=membership.role,
        created_at=membership.created_at,
        updated_at=membership.updated_at,
    )


@router.get("/{org_id}", response_model=OrgResponse)
async def get_org(
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> OrgResponse:
    service = OrgService(session, redis, settings)
    org = await service.get_org(ctx.org_id)
    return OrgResponse.model_validate(org)


@router.patch("/{org_id}", response_model=OrgResponse)
async def update_org(
    body: OrgUpdateRequest,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> OrgResponse:
    service = OrgService(session, redis, settings)
    org = await service.update_org(
        org_id=ctx.org_id,
        name=body.name,
        actor=ctx.user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return OrgResponse.model_validate(org)


@router.get("/{org_id}/members", response_model=list[OrgMemberResponse])
async def list_members(
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.MEMBER_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> list[OrgMemberResponse]:
    service = OrgService(session, redis, settings)
    return await service.list_members(ctx.org_id)


@router.post(
    "/{org_id}/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def invite_member(
    body: InviteMemberRequest,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.MEMBER_INVITE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> InvitationResponse:
    service = OrgService(session, redis, settings)
    org = await service.get_org(ctx.org_id)
    invitation, raw_token = await service.invite_member(
        org_id=ctx.org_id,
        email=str(body.email),
        role=body.role,
        actor=ctx.user,
        actor_role=ctx.membership.role,
        request_id=request_id,
        ip_address=ip_address,
    )
    email_sender = build_email_sender(settings)
    await email_sender.send_invitation(
        to_email=str(body.email),
        org_name=org.name,
        role=body.role.value,
        invite_token=raw_token,
    )
    response = InvitationResponse.model_validate(invitation)
    exposed_token = raw_token if settings.environment == "test" else None
    return response.model_copy(update={"invite_token": exposed_token})


@router.patch("/{org_id}/members/{user_id}", response_model=OrgMemberResponse)
async def update_member_role(
    user_id: uuid.UUID,
    body: UpdateMemberRoleRequest,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.MEMBER_ROLE_UPDATE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> OrgMemberResponse:
    service = OrgService(session, redis, settings)
    return await service.update_member_role(
        org_id=ctx.org_id,
        target_user_id=user_id,
        new_role=body.role,
        actor=ctx.user,
        actor_role=ctx.membership.role,
        request_id=request_id,
        ip_address=ip_address,
    )


@router.delete("/{org_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    user_id: uuid.UUID,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.MEMBER_REMOVE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> Response:
    service = OrgService(session, redis, settings)
    await service.remove_member(
        org_id=ctx.org_id,
        target_user_id=user_id,
        actor=ctx.user,
        actor_role=ctx.membership.role,
        request_id=request_id,
        ip_address=ip_address,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
