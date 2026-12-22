import uuid

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.meeting import Meeting, MeetingStatus
from app.db.models.pipeline import MeetingStatusTransition
from app.errors import AppError
from app.services.audit import AuditService

ALLOWED_TRANSITIONS: dict[MeetingStatus, frozenset[MeetingStatus]] = {
    MeetingStatus.CREATED: frozenset({MeetingStatus.UPLOADED, MeetingStatus.FAILED}),
    MeetingStatus.UPLOADED: frozenset(
        {MeetingStatus.TRANSCRIBING, MeetingStatus.UPLOADED, MeetingStatus.FAILED}
    ),
    MeetingStatus.TRANSCRIBING: frozenset({MeetingStatus.DIARIZING, MeetingStatus.FAILED}),
    MeetingStatus.DIARIZING: frozenset({MeetingStatus.ANALYZING, MeetingStatus.FAILED}),
    MeetingStatus.ANALYZING: frozenset({MeetingStatus.REVIEWING, MeetingStatus.FAILED}),
    MeetingStatus.REVIEWING: frozenset({MeetingStatus.AWAITING_APPROVAL, MeetingStatus.FAILED}),
    MeetingStatus.AWAITING_APPROVAL: frozenset(
        {MeetingStatus.FINALIZED, MeetingStatus.TRANSCRIBING, MeetingStatus.FAILED}
    ),
    MeetingStatus.FINALIZED: frozenset(),
    MeetingStatus.FAILED: frozenset(
        {
            MeetingStatus.UPLOADED,
            MeetingStatus.TRANSCRIBING,
            MeetingStatus.DIARIZING,
            MeetingStatus.ANALYZING,
            MeetingStatus.REVIEWING,
            MeetingStatus.AWAITING_APPROVAL,
        }
    ),
}


def can_transition(from_status: MeetingStatus, to_status: MeetingStatus) -> bool:
    if from_status == to_status:
        return True
    return to_status in ALLOWED_TRANSITIONS[from_status]


def assert_valid_transition(from_status: MeetingStatus, to_status: MeetingStatus) -> None:
    if not can_transition(from_status, to_status):
        raise AppError(
            code="INVALID_MEETING_TRANSITION",
            message=f"Cannot transition meeting from {from_status.value} to {to_status.value}",
            status_code=status.HTTP_409_CONFLICT,
            details={"from_status": from_status.value, "to_status": to_status.value},
        )


async def transition_meeting_status(
    session: AsyncSession,
    meeting: Meeting,
    to_status: MeetingStatus,
    *,
    actor_user_id: uuid.UUID | None = None,
    reason: str | None = None,
    request_id: str | None = None,
) -> None:
    from_status = meeting.status
    if from_status == to_status:
        return
    assert_valid_transition(from_status, to_status)
    meeting.status = to_status
    session.add(
        MeetingStatusTransition(
            meeting_id=meeting.id,
            org_id=meeting.org_id,
            from_status=from_status.value,
            to_status=to_status.value,
            actor_user_id=actor_user_id,
            reason=reason,
        )
    )
    audit = AuditService(session)
    await audit.record(
        action="meeting.status_changed",
        resource_type="meeting",
        resource_id=meeting.id,
        org_id=meeting.org_id,
        actor_user_id=actor_user_id,
        request_id=request_id,
        details={
            "from_status": from_status.value,
            "to_status": to_status.value,
            "reason": reason,
        },
    )
    await session.flush()
