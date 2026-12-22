import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import sqlalchemy as sa
from fastapi import Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.authz.permissions import MeetingPermission, OrgPermission
from app.authz.policies import has_meeting_permission, has_org_permission
from app.db.models.meeting import Meeting, MeetingPermissionGrant
from app.db.models.org import Membership
from app.db.models.user import User
from app.db.session import get_db_session
from app.errors import AppError


@dataclass(frozen=True, slots=True)
class OrgAccessContext:
    org_id: uuid.UUID
    membership: Membership
    user: User


@dataclass(frozen=True, slots=True)
class MeetingAccessContext:
    meeting: Meeting
    membership: Membership
    grant: MeetingPermissionGrant | None
    user: User


async def get_org_membership(
    org_id: uuid.UUID,
    session: AsyncSession,
    user_id: uuid.UUID,
) -> Membership:
    membership = (
        await session.execute(
            sa.select(Membership).where(
                Membership.org_id == org_id,
                Membership.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if membership is None:
        raise AppError(
            code="ORG_ACCESS_DENIED",
            message="You do not have access to this organization",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return membership


def require_org_permission(
    permission: OrgPermission,
) -> Callable[..., Awaitable[OrgAccessContext]]:
    async def dependency(
        org_id: uuid.UUID,
        user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
    ) -> OrgAccessContext:
        membership = await get_org_membership(org_id, session, user.id)
        if not has_org_permission(membership.role, permission):
            raise AppError(
                code="INSUFFICIENT_ORG_PERMISSION",
                message=f"Missing required permission: {permission.value}",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return OrgAccessContext(org_id=org_id, membership=membership, user=user)

    return dependency


def require_meeting_permission(
    permission: MeetingPermission,
) -> Callable[..., Awaitable[MeetingAccessContext]]:
    async def dependency(
        org_id: uuid.UUID,
        meeting_id: uuid.UUID,
        user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
    ) -> MeetingAccessContext:
        membership = await get_org_membership(org_id, session, user.id)
        meeting = (
            await session.execute(
                sa.select(Meeting).where(Meeting.id == meeting_id, Meeting.org_id == org_id)
            )
        ).scalar_one_or_none()
        if meeting is None:
            raise AppError(
                code="MEETING_NOT_FOUND",
                message="Meeting not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        grant = (
            await session.execute(
                sa.select(MeetingPermissionGrant).where(
                    MeetingPermissionGrant.meeting_id == meeting.id,
                    MeetingPermissionGrant.user_id == user.id,
                )
            )
        ).scalar_one_or_none()
        grant_role = grant.role if grant is not None else None
        if not has_meeting_permission(membership.role, grant_role, permission):
            raise AppError(
                code="INSUFFICIENT_MEETING_PERMISSION",
                message=f"Missing required meeting permission: {permission.value}",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return MeetingAccessContext(
            meeting=meeting,
            membership=membership,
            grant=grant,
            user=user,
        )

    return dependency
