import uuid

from fastapi import APIRouter, Depends, Response, status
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
from app.db.session import get_db_session
from app.schemas.meeting import (
    MeetingCreateRequest,
    MeetingPermissionResponse,
    MeetingPermissionUpsertRequest,
    MeetingResponse,
    MeetingUpdateRequest,
)
from app.services.meetings import MeetingService

router = APIRouter(prefix="/orgs/{org_id}/meetings", tags=["meetings"])


@router.post("", response_model=MeetingResponse, status_code=status.HTTP_201_CREATED)
async def create_meeting(
    body: MeetingCreateRequest,
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.MEETING_CREATE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> MeetingResponse:
    service = MeetingService(session, redis, settings)
    meeting = await service.create_meeting(
        org_id=ctx.org_id,
        actor=ctx.user,
        title=body.title,
        description=body.description,
        duration_seconds=body.duration_seconds,
        audio_size_bytes=body.audio_size_bytes,
        consent_recorded=body.consent_recorded,
        scheduled_at=body.scheduled_at,
        request_id=request_id,
        ip_address=ip_address,
    )
    return MeetingResponse.model_validate(meeting)


@router.get("", response_model=list[MeetingResponse])
async def list_meetings(
    ctx: OrgAccessContext = Depends(require_org_permission(OrgPermission.ORG_READ)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> list[MeetingResponse]:
    service = MeetingService(session, redis, settings)
    meetings = await service.list_accessible_meetings(
        org_id=ctx.org_id,
        user_id=ctx.user.id,
        org_role=ctx.membership.role,
    )
    return [MeetingResponse.model_validate(meeting) for meeting in meetings]


@router.get("/{meeting_id}", response_model=MeetingResponse)
async def get_meeting(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.VIEW)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> MeetingResponse:
    service = MeetingService(session, redis, settings)
    await service.record_access(
        meeting=ctx.meeting,
        actor=ctx.user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return MeetingResponse.model_validate(ctx.meeting)


@router.patch("/{meeting_id}", response_model=MeetingResponse)
async def update_meeting(
    body: MeetingUpdateRequest,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.EDIT)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> MeetingResponse:
    service = MeetingService(session, redis, settings)
    updates = body.model_dump(exclude_unset=True)
    meeting = await service.update_meeting(
        meeting=ctx.meeting,
        updates=updates,
        actor=ctx.user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return MeetingResponse.model_validate(meeting)


@router.delete("/{meeting_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_meeting(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.DELETE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> Response:
    service = MeetingService(session, redis, settings)
    await service.delete_meeting(
        meeting=ctx.meeting,
        actor=ctx.user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{meeting_id}/permissions", response_model=list[MeetingPermissionResponse])
async def list_meeting_permissions(
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.SHARE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
) -> list[MeetingPermissionResponse]:
    service = MeetingService(session, redis, settings)
    grants = await service.list_permissions(ctx.meeting.id)
    return [MeetingPermissionResponse.model_validate(grant) for grant in grants]


@router.post("/{meeting_id}/permissions", response_model=MeetingPermissionResponse)
async def upsert_meeting_permission(
    body: MeetingPermissionUpsertRequest,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.SHARE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> MeetingPermissionResponse:
    service = MeetingService(session, redis, settings)
    grant = await service.upsert_permission(
        meeting=ctx.meeting,
        target_user_id=body.user_id,
        role=body.role,
        actor=ctx.user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return MeetingPermissionResponse.model_validate(grant)


@router.delete("/{meeting_id}/permissions/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_meeting_permission(
    user_id: uuid.UUID,
    ctx: MeetingAccessContext = Depends(require_meeting_permission(MeetingPermission.SHARE)),
    session: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_app_settings),
    request_id: str | None = Depends(get_request_id),
    ip_address: str | None = Depends(get_client_ip),
) -> Response:
    service = MeetingService(session, redis, settings)
    await service.revoke_permission(
        meeting=ctx.meeting,
        target_user_id=user_id,
        actor=ctx.user,
        request_id=request_id,
        ip_address=ip_address,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
