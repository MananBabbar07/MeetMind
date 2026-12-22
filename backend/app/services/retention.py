from datetime import UTC, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.meeting import Meeting, MeetingStatus
from app.db.models.pipeline import Embedding, Transcript, TranscriptSegment
from app.db.models.policy import OrgPolicy
from app.db.models.qa import QAMessage, QAMessageMeeting
from app.db.models.user import User
from app.services.audit import AuditService
from app.storage.interface import Storage


async def _delete_storage_key_safely(storage: Storage, key: str | None) -> None:
    if not key:
        return
    if await storage.exists(key):
        await storage.delete(key)


async def purge_expired_audio(
    session: AsyncSession,
    storage: Storage,
    *,
    now: datetime | None = None,
) -> dict[str, int]:
    current = now or datetime.now(UTC)
    policies = list((await session.execute(sa.select(OrgPolicy))).scalars().all())
    audio_purged_count = 0
    transcript_purged_count = 0
    audit = AuditService(session)

    for policy in policies:
        meetings = list(
            (await session.execute(sa.select(Meeting).where(Meeting.org_id == policy.org_id)))
            .scalars()
            .all()
        )
        for meeting in meetings:
            has_audio = bool(meeting.audio_storage_key or meeting.normalized_audio_storage_key)
            if has_audio and not meeting.audio_purged:
                should_purge_audio = False
                if policy.audio_retention_days == 0:
                    should_purge_audio = meeting.status in (
                        MeetingStatus.AWAITING_APPROVAL,
                        MeetingStatus.FINALIZED,
                    )
                else:
                    cutoff = current - timedelta(days=policy.audio_retention_days)
                    reference_ts = meeting.finalized_at or meeting.ended_at or meeting.created_at
                    should_purge_audio = reference_ts <= cutoff

                if should_purge_audio:
                    await _delete_storage_key_safely(storage, meeting.audio_storage_key)
                    await _delete_storage_key_safely(storage, meeting.normalized_audio_storage_key)
                    meeting.audio_storage_key = None
                    meeting.normalized_audio_storage_key = None
                    meeting.audio_purged = True
                    meeting.audio_purged_at = current
                    audio_purged_count += 1
                    await audit.record(
                        action="meeting.audio_purged",
                        resource_type="meeting",
                        resource_id=meeting.id,
                        org_id=meeting.org_id,
                        details={"retention_days": policy.audio_retention_days},
                    )

            if policy.transcript_retention_days is not None and not meeting.transcript_purged:
                t_cutoff = current - timedelta(days=policy.transcript_retention_days)
                t_ref = meeting.finalized_at or meeting.ended_at or meeting.created_at
                if t_ref <= t_cutoff:
                    await session.execute(
                        sa.delete(Embedding).where(Embedding.meeting_id == meeting.id)
                    )
                    await session.execute(
                        sa.delete(TranscriptSegment).where(
                            TranscriptSegment.meeting_id == meeting.id
                        )
                    )
                    await session.execute(
                        sa.delete(Transcript).where(Transcript.meeting_id == meeting.id)
                    )
                    meeting.summary = None
                    meeting.transcript_purged = True
                    meeting.transcript_purged_at = current
                    transcript_purged_count += 1
                    await audit.record(
                        action="meeting.transcript_purged",
                        resource_type="meeting",
                        resource_id=meeting.id,
                        org_id=meeting.org_id,
                        details={"retention_days": policy.transcript_retention_days},
                    )

    await session.flush()
    return {
        "audio_purged": audio_purged_count,
        "transcripts_purged": transcript_purged_count,
    }


async def hard_delete_meeting(
    session: AsyncSession,
    storage: Storage,
    *,
    meeting: Meeting,
    actor: User,
    request_id: str | None = None,
    ip_address: str | None = None,
) -> None:
    meeting_id = meeting.id
    org_id = meeting.org_id
    orig_key = meeting.audio_storage_key
    norm_key = meeting.normalized_audio_storage_key

    await _delete_storage_key_safely(storage, orig_key)
    await _delete_storage_key_safely(storage, norm_key)

    referencing_msg_ids = list(
        (
            await session.execute(
                sa.select(QAMessageMeeting.qa_message_id).where(
                    QAMessageMeeting.meeting_id == meeting_id
                )
            )
        )
        .scalars()
        .all()
    )
    if referencing_msg_ids:
        await session.execute(sa.delete(QAMessage).where(QAMessage.id.in_(referencing_msg_ids)))

    await session.delete(meeting)
    audit = AuditService(session)
    await audit.record(
        action="meeting.deleted",
        resource_type="meeting",
        resource_id=meeting_id,
        org_id=org_id,
        actor_user_id=actor.id,
        request_id=request_id,
        ip_address=ip_address,
        details={"meeting_id": str(meeting_id)},
    )
    await session.commit()
