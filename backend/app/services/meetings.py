import math
import uuid
from datetime import datetime

import sqlalchemy as sa
from fastapi import status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.permissions import OrgPermission
from app.authz.policies import can_grant_meeting_role, has_org_permission
from app.config import Settings
from app.db.models.consent import ConsentSource
from app.db.models.meeting import Meeting, MeetingPermissionGrant, MeetingRole, MeetingStatus
from app.db.models.org import Membership, OrgRole
from app.db.models.user import User
from app.errors import AppError
from app.services.audit import AuditService
from app.services.consent import ConsentService
from app.services.quotas import QuotaService


class MeetingService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._audit = AuditService(session)
        self._consent = ConsentService(session)
        self._quotas = QuotaService(session, redis, settings)

    async def create_meeting(
        self,
        *,
        org_id: uuid.UUID,
        actor: User,
        title: str,
        description: str | None = None,
        duration_seconds: int = 0,
        audio_size_bytes: int = 0,
        consent_recorded: bool = False,
        scheduled_at: datetime | None = None,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> Meeting:
        minutes_delta = math.ceil(duration_seconds / 60) if duration_seconds > 0 else 0
        await self._quotas.check_and_consume(
            org_id,
            requests=1,
            meeting_minutes=minutes_delta,
            storage_bytes=audio_size_bytes,
        )

        meeting = Meeting(
            org_id=org_id,
            created_by=actor.id,
            title=title.strip(),
            description=description,
            duration_seconds=duration_seconds,
            audio_size_bytes=audio_size_bytes,
            consent_recorded=consent_recorded,
            scheduled_at=scheduled_at,
        )
        self._session.add(meeting)
        await self._session.flush()

        grant = MeetingPermissionGrant(
            meeting_id=meeting.id,
            user_id=actor.id,
            role=MeetingRole.OWNER,
            granted_by=actor.id,
        )
        self._session.add(grant)
        if consent_recorded:
            await self._consent.record(
                org_id=org_id,
                meeting_id=meeting.id,
                user_id=actor.id,
                notice_version=self._settings.consent_notice_version,
                source=ConsentSource.UPLOAD,
                request_id=request_id,
                ip_address=ip_address,
            )
        await self._audit.record(
            action="meeting.created",
            resource_type="meeting",
            resource_id=meeting.id,
            org_id=org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"title": meeting.title, "duration_seconds": duration_seconds},
        )
        await self._session.commit()
        return meeting

    async def list_accessible_meetings(
        self,
        *,
        org_id: uuid.UUID,
        user_id: uuid.UUID,
        org_role: OrgRole,
    ) -> list[Meeting]:
        if has_org_permission(org_role, OrgPermission.MEETING_ADMIN_ALL):
            stmt = (
                sa.select(Meeting)
                .where(Meeting.org_id == org_id)
                .order_by(Meeting.created_at.desc())
            )
        else:
            stmt = (
                sa.select(Meeting)
                .join(MeetingPermissionGrant, MeetingPermissionGrant.meeting_id == Meeting.id)
                .where(Meeting.org_id == org_id, MeetingPermissionGrant.user_id == user_id)
                .order_by(Meeting.created_at.desc())
            )
        return list((await self._session.execute(stmt)).scalars().all())

    async def record_access(
        self,
        *,
        meeting: Meeting,
        actor: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        await self._quotas.check_and_consume(meeting.org_id, requests=1)
        await self._audit.record(
            action="meeting.accessed",
            resource_type="meeting",
            resource_id=meeting.id,
            org_id=meeting.org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
        )
        await self._session.commit()

    async def update_meeting(
        self,
        *,
        meeting: Meeting,
        updates: dict[str, object],
        actor: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> Meeting:
        minutes_delta = 0
        storage_delta = 0
        new_duration = updates.get("duration_seconds")
        if isinstance(new_duration, int) and new_duration > meeting.duration_seconds:
            minutes_delta = math.ceil((new_duration - meeting.duration_seconds) / 60)
        new_size = updates.get("audio_size_bytes")
        if isinstance(new_size, int) and new_size > meeting.audio_size_bytes:
            storage_delta = new_size - meeting.audio_size_bytes

        await self._quotas.check_and_consume(
            meeting.org_id,
            requests=1,
            meeting_minutes=minutes_delta,
            storage_bytes=storage_delta,
        )

        for field_name, value in updates.items():
            if field_name == "status" and isinstance(value, MeetingStatus):
                meeting.status = value
            elif field_name == "title" and isinstance(value, str):
                meeting.title = value.strip()
            else:
                setattr(meeting, field_name, value)

        await self._session.flush()
        await self._audit.record(
            action="meeting.updated",
            resource_type="meeting",
            resource_id=meeting.id,
            org_id=meeting.org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={"fields": sorted(updates.keys())},
        )
        await self._session.commit()
        return meeting

    async def delete_meeting(
        self,
        *,
        meeting: Meeting,
        actor: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        meeting_id = meeting.id
        org_id = meeting.org_id
        await self._session.delete(meeting)
        await self._audit.record(
            action="meeting.deleted",
            resource_type="meeting",
            resource_id=meeting_id,
            org_id=org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
        )
        await self._session.commit()

    async def list_permissions(self, meeting_id: uuid.UUID) -> list[MeetingPermissionGrant]:
        stmt = (
            sa.select(MeetingPermissionGrant)
            .where(MeetingPermissionGrant.meeting_id == meeting_id)
            .order_by(MeetingPermissionGrant.created_at.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def _count_meeting_owners(self, meeting_id: uuid.UUID) -> int:
        stmt = (
            sa.select(sa.func.count())
            .select_from(MeetingPermissionGrant)
            .where(
                MeetingPermissionGrant.meeting_id == meeting_id,
                MeetingPermissionGrant.role == MeetingRole.OWNER,
            )
        )
        return int((await self._session.execute(stmt)).scalar_one())

    async def upsert_permission(
        self,
        *,
        meeting: Meeting,
        target_user_id: uuid.UUID,
        role: MeetingRole,
        actor: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> MeetingPermissionGrant:
        target_membership = (
            await self._session.execute(
                sa.select(Membership).where(
                    Membership.org_id == meeting.org_id,
                    Membership.user_id == target_user_id,
                )
            )
        ).scalar_one_or_none()
        if target_membership is None:
            raise AppError(
                code="TARGET_NOT_ORG_MEMBER",
                message="Target user must belong to the organization",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if not can_grant_meeting_role(target_membership.role, role):
            raise AppError(
                code="FORBIDDEN_MEETING_ROLE",
                message="Guests cannot be granted meeting owner role",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        grant = (
            await self._session.execute(
                sa.select(MeetingPermissionGrant).where(
                    MeetingPermissionGrant.meeting_id == meeting.id,
                    MeetingPermissionGrant.user_id == target_user_id,
                )
            )
        ).scalar_one_or_none()
        if grant is not None:
            if (
                grant.role == MeetingRole.OWNER
                and role != MeetingRole.OWNER
                and await self._count_meeting_owners(meeting.id) <= 1
            ):
                raise AppError(
                    code="LAST_MEETING_OWNER_PROTECTED",
                    message="Cannot demote the last meeting owner",
                    status_code=status.HTTP_409_CONFLICT,
                )
            grant.role = role
            grant.granted_by = actor.id
        else:
            grant = MeetingPermissionGrant(
                meeting_id=meeting.id,
                user_id=target_user_id,
                role=role,
                granted_by=actor.id,
            )
            self._session.add(grant)

        await self._session.flush()
        await self._audit.record(
            action="meeting.permission.granted",
            resource_type="meeting_permission",
            resource_id=grant.id,
            org_id=meeting.org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={
                "meeting_id": str(meeting.id),
                "target_user_id": str(target_user_id),
                "role": role.value,
            },
        )
        await self._session.commit()
        return grant

    async def revoke_permission(
        self,
        *,
        meeting: Meeting,
        target_user_id: uuid.UUID,
        actor: User,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> None:
        grant = (
            await self._session.execute(
                sa.select(MeetingPermissionGrant).where(
                    MeetingPermissionGrant.meeting_id == meeting.id,
                    MeetingPermissionGrant.user_id == target_user_id,
                )
            )
        ).scalar_one_or_none()
        if grant is None:
            raise AppError(
                code="PERMISSION_NOT_FOUND",
                message="Meeting permission grant not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if grant.role == MeetingRole.OWNER and await self._count_meeting_owners(meeting.id) <= 1:
            raise AppError(
                code="LAST_MEETING_OWNER_PROTECTED",
                message="Cannot revoke the last meeting owner",
                status_code=status.HTTP_409_CONFLICT,
            )

        grant_id = grant.id
        await self._session.delete(grant)
        await self._audit.record(
            action="meeting.permission.revoked",
            resource_type="meeting_permission",
            resource_id=grant_id,
            org_id=meeting.org_id,
            actor_user_id=actor.id,
            request_id=request_id,
            ip_address=ip_address,
            details={
                "meeting_id": str(meeting.id),
                "target_user_id": str(target_user_id),
            },
        )
        await self._session.commit()
