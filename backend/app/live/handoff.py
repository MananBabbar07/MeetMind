import math
import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models.meeting import Meeting, MeetingStatus
from app.live.chunks import assemble_meeting_wav
from app.pipeline.orchestrator import BatchPipelineOrchestrator, PipelineDependencies
from app.pipeline.state_machine import transition_meeting_status
from app.services.audit import AuditService
from app.services.quotas import QuotaService
from app.storage.interface import Storage
from app.worker.tasks import run_meeting_pipeline


async def complete_live_handoff(
    *,
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
    storage: Storage,
    deps: PipelineDependencies,
    org_id: uuid.UUID,
    meeting_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    chunk_keys: list[str],
    run_sync: bool = False,
) -> tuple[str, int]:
    storage_key, size_bytes, duration_seconds = await assemble_meeting_wav(
        storage,
        org_id,
        meeting_id,
        chunk_keys,
    )
    meeting = (
        await session.execute(
            sa.select(Meeting).where(Meeting.id == meeting_id, Meeting.org_id == org_id)
        )
    ).scalar_one_or_none()
    if meeting is None:
        return storage_key, duration_seconds

    meeting.audio_storage_key = storage_key
    meeting.original_filename = "live-session.wav"
    meeting.content_type = "audio/wav"
    meeting.audio_size_bytes = size_bytes
    meeting.duration_seconds = duration_seconds
    meeting.ended_at = datetime.now(UTC)

    minutes_charged = max(1, math.ceil(duration_seconds / 60))
    quotas = QuotaService(session, redis, settings)
    await quotas.check_and_consume(
        org_id,
        requests=1,
        meeting_minutes=minutes_charged,
        storage_bytes=size_bytes,
    )

    if meeting.status == MeetingStatus.CREATED:
        await transition_meeting_status(
            session,
            meeting,
            MeetingStatus.UPLOADED,
            actor_user_id=actor_user_id,
            reason="live_session_handoff",
        )
    audit = AuditService(session)
    await audit.record(
        action="live.handoff_enqueued",
        resource_type="meeting",
        resource_id=meeting.id,
        org_id=org_id,
        actor_user_id=actor_user_id,
        details={
            "storage_key": storage_key,
            "duration_seconds": duration_seconds,
            "chunks_assembled": len(chunk_keys),
            "run_sync": run_sync,
        },
    )
    await session.commit()

    if run_sync:
        orchestrator = BatchPipelineOrchestrator(session, settings, deps)
        await orchestrator.run(meeting.id, actor_user_id=actor_user_id, force=True)
    else:
        run_meeting_pipeline.delay(str(meeting.id), str(actor_user_id), True, None)
    return storage_key, duration_seconds
