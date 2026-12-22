import uuid

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.meeting import Meeting
from app.db.models.pipeline import (
    ActionItem,
    Decision,
    Embedding,
    ExtractedItemStatus,
    OpenQuestion,
    TranscriptSegment,
)
from app.embeddings.chunker import ChunkableSegment, chunk_speaker_turns
from app.embeddings.interface import Embedder


class EmbeddingService:
    def __init__(self, session: AsyncSession, embedder: Embedder) -> None:
        self._session = session
        self._embedder = embedder

    async def embed_meeting(self, meeting: Meeting) -> int:
        await self._session.execute(sa.delete(Embedding).where(Embedding.meeting_id == meeting.id))

        segments = list(
            (
                await self._session.execute(
                    sa.select(TranscriptSegment)
                    .where(
                        TranscriptSegment.meeting_id == meeting.id,
                        TranscriptSegment.is_quarantined.is_(False),
                    )
                    .order_by(TranscriptSegment.sequence_num.asc())
                )
            )
            .scalars()
            .all()
        )
        chunkable: list[ChunkableSegment] = [seg for seg in segments]
        chunks = chunk_speaker_turns(chunkable)

        records_meta: list[tuple[str, uuid.UUID, uuid.UUID | None, str, int, int, str | None]] = []
        for chunk in chunks:
            seg_uuid = (
                chunk.first_segment_id if isinstance(chunk.first_segment_id, uuid.UUID) else None
            )
            records_meta.append(
                (
                    "transcript_chunk",
                    meeting.id,
                    seg_uuid,
                    chunk.content,
                    chunk.start_ms,
                    chunk.end_ms,
                    chunk.speaker_label,
                )
            )

        approved_actions = (
            (
                await self._session.execute(
                    sa.select(ActionItem).where(
                        ActionItem.meeting_id == meeting.id,
                        ActionItem.status == ExtractedItemStatus.APPROVED,
                    )
                )
            )
            .scalars()
            .all()
        )
        approved_decisions = (
            (
                await self._session.execute(
                    sa.select(Decision).where(
                        Decision.meeting_id == meeting.id,
                        Decision.status == ExtractedItemStatus.APPROVED,
                    )
                )
            )
            .scalars()
            .all()
        )
        approved_questions = (
            (
                await self._session.execute(
                    sa.select(OpenQuestion).where(
                        OpenQuestion.meeting_id == meeting.id,
                        OpenQuestion.status == ExtractedItemStatus.APPROVED,
                    )
                )
            )
            .scalars()
            .all()
        )

        typed_groups: list[tuple[str, list[ActionItem | Decision | OpenQuestion]]] = [
            ("action_item", list(approved_actions)),
            ("decision", list(approved_decisions)),
            ("open_question", list(approved_questions)),
        ]
        for source_type, items in typed_groups:
            for item in items:
                records_meta.append(
                    (
                        source_type,
                        item.id,
                        item.transcript_segment_id,
                        item.text,
                        item.timestamp_start_ms,
                        item.timestamp_end_ms,
                        None,
                    )
                )

        if not records_meta:
            return 0

        vectors = self._embedder.embed([meta[3] for meta in records_meta])
        for meta, vector in zip(records_meta, vectors, strict=True):
            source_type, source_id, seg_id, content, start_ms, end_ms, speaker = meta
            self._session.add(
                Embedding(
                    org_id=meeting.org_id,
                    meeting_id=meeting.id,
                    transcript_segment_id=seg_id,
                    source_type=source_type,
                    source_id=source_id,
                    content=content,
                    start_ms=start_ms,
                    end_ms=end_ms,
                    speaker_label=speaker,
                    embedding=vector,
                    model_name=self._embedder.model_name,
                )
            )
        await self._session.flush()
        return len(records_meta)

    async def reembed_item(
        self,
        *,
        org_id: uuid.UUID,
        meeting_id: uuid.UUID,
        source_type: str,
        source_id: uuid.UUID,
        transcript_segment_id: uuid.UUID | None,
        content: str,
        start_ms: int,
        end_ms: int,
    ) -> None:
        await self._session.execute(
            sa.delete(Embedding).where(
                Embedding.meeting_id == meeting_id,
                Embedding.source_type == source_type,
                Embedding.source_id == source_id,
            )
        )
        vector = self._embedder.embed([content])[0]
        self._session.add(
            Embedding(
                org_id=org_id,
                meeting_id=meeting_id,
                transcript_segment_id=transcript_segment_id,
                source_type=source_type,
                source_id=source_id,
                content=content,
                start_ms=start_ms,
                end_ms=end_ms,
                speaker_label=None,
                embedding=vector,
                model_name=self._embedder.model_name,
            )
        )
        await self._session.flush()
