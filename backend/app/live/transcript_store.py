import uuid

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.pipeline import Transcript, TranscriptKind, TranscriptSegment


class LiveDraftStore:
    def __init__(self, session: AsyncSession, model_name: str) -> None:
        self._session = session
        self._model_name = model_name

    async def get_or_create_transcript(self, meeting_id: uuid.UUID) -> Transcript:
        existing = (
            await self._session.execute(
                sa.select(Transcript)
                .where(
                    Transcript.meeting_id == meeting_id,
                    Transcript.kind == TranscriptKind.LIVE,
                    Transcript.is_superseded.is_(False),
                )
                .order_by(Transcript.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        transcript = Transcript(
            meeting_id=meeting_id,
            kind=TranscriptKind.LIVE,
            language="en",
            model_name=self._model_name,
            speaker_count=2,
            is_superseded=False,
        )
        self._session.add(transcript)
        await self._session.flush()
        return transcript

    async def append_segment(
        self,
        *,
        meeting_id: uuid.UUID,
        speaker_label: str,
        start_ms: int,
        end_ms: int,
        text: str,
        sequence_num: int,
    ) -> TranscriptSegment:
        transcript = await self.get_or_create_transcript(meeting_id)
        seg = TranscriptSegment(
            transcript_id=transcript.id,
            meeting_id=meeting_id,
            speaker_label=speaker_label,
            start_ms=start_ms,
            end_ms=max(start_ms + 1, end_ms),
            text=text,
            redacted_text=text,
            sequence_num=sequence_num,
        )
        self._session.add(seg)
        await self._session.flush()
        return seg


async def supersede_live_drafts(session: AsyncSession, meeting_id: uuid.UUID) -> int:
    result = await session.execute(
        sa.update(Transcript)
        .where(
            Transcript.meeting_id == meeting_id,
            Transcript.kind == TranscriptKind.LIVE,
            Transcript.is_superseded.is_(False),
        )
        .values(is_superseded=True)
    )
    rowcount = getattr(result, "rowcount", 0)
    return int(rowcount or 0)
