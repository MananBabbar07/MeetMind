import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.consent import ConsentRecord, ConsentSource
from app.db.models.meeting import Meeting
from app.db.models.policy import OrgPolicy
from app.errors import AppError
from app.services.audit import AuditService


class ConsentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit = AuditService(session)

    async def record(
        self,
        *,
        org_id: uuid.UUID,
        meeting_id: uuid.UUID,
        user_id: uuid.UUID,
        notice_version: str,
        source: ConsentSource,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> ConsentRecord:
        record = ConsentRecord(
            org_id=org_id,
            meeting_id=meeting_id,
            user_id=user_id,
            acknowledged_at=datetime.now(UTC),
            notice_version=notice_version,
            source=source,
        )
        self._session.add(record)
        meeting = (
            await self._session.execute(
                sa.select(Meeting).where(Meeting.id == meeting_id, Meeting.org_id == org_id)
            )
        ).scalar_one_or_none()
        if meeting is not None:
            meeting.consent_recorded = True
        await self._session.flush()
        await self._audit.record(
            action="meeting.consent_recorded",
            resource_type="consent_record",
            resource_id=record.id,
            org_id=org_id,
            actor_user_id=user_id,
            request_id=request_id,
            ip_address=ip_address,
            details={
                "meeting_id": str(meeting_id),
                "notice_version": notice_version,
                "source": source.value,
            },
        )
        return record

    async def list_for_meeting(
        self, org_id: uuid.UUID, meeting_id: uuid.UUID
    ) -> list[ConsentRecord]:
        stmt = (
            sa.select(ConsentRecord)
            .where(ConsentRecord.org_id == org_id, ConsentRecord.meeting_id == meeting_id)
            .order_by(ConsentRecord.acknowledged_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def has_consent(
        self,
        org_id: uuid.UUID,
        meeting_id: uuid.UUID,
        *,
        source: ConsentSource | None = None,
    ) -> bool:
        conditions = [ConsentRecord.org_id == org_id, ConsentRecord.meeting_id == meeting_id]
        if source is not None:
            conditions.append(ConsentRecord.source == source)
        found = (
            await self._session.execute(sa.select(ConsentRecord.id).where(*conditions).limit(1))
        ).scalar_one_or_none()
        return found is not None

    async def ensure_consent(
        self,
        org_id: uuid.UUID,
        meeting_id: uuid.UUID,
        *,
        source: ConsentSource,
    ) -> None:
        policy = (
            await self._session.execute(sa.select(OrgPolicy).where(OrgPolicy.org_id == org_id))
        ).scalar_one_or_none()
        if policy is not None and not policy.consent_required:
            return
        if not await self.has_consent(org_id, meeting_id, source=source):
            raise AppError(
                code="CONSENT_REQUIRED",
                message=f"Recording consent must be acknowledged before {source.value}",
                status_code=status.HTTP_403_FORBIDDEN,
            )
