import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.action_items import run_action_items_agent
from app.agents.chunking import AgentSegment
from app.agents.decisions import run_decisions_agent
from app.agents.judge import run_judge
from app.agents.open_questions import run_open_questions_agent
from app.agents.reviewer import run_reviewer
from app.agents.sentiment import run_sentiment_agent
from app.agents.summarizer import run_summarizer
from app.config import Settings
from app.db.models.meeting import Meeting, MeetingStatus
from app.db.models.pipeline import (
    ActionItem,
    Decision,
    DiarizationStatus,
    ExtractedItemStatus,
    LLMUsage,
    OpenQuestion,
    PIIMapping,
    PipelineJob,
    PipelineJobStatus,
    PipelineStageRun,
    StageStatus,
    Transcript,
    TranscriptKind,
    TranscriptSegment,
)
from app.db.models.policy import OrgPolicy, PIIMode
from app.embeddings.interface import Embedder
from app.embeddings.service import EmbeddingService
from app.guardrails.injection import detect_injection
from app.guardrails.pii import PIIRedactor, restore_placeholders
from app.live.transcript_store import supersede_live_drafts
from app.llm.interface import LLMCompletionResponse, LLMProvider
from app.logging import get_logger
from app.observability.metrics import add_llm_cost
from app.pipeline.audio import AudioNormalizer
from app.pipeline.diarize import (
    Diarizer,
    align_words_to_turns,
    group_words_into_segments,
)
from app.pipeline.state_machine import transition_meeting_status
from app.pipeline.transcribe import Transcriber, WordTimestamp
from app.security.encryption import EncryptedBlob, build_key_provider
from app.storage.interface import Storage

logger = get_logger(__name__)

STAGE_ORDER: tuple[str, ...] = (
    "normalize",
    "transcribe",
    "diarize",
    "guardrails",
    "agents",
    "reviewer",
    "judge",
    "awaiting_approval",
)


@dataclass(frozen=True, slots=True)
class PipelineDependencies:
    storage: Storage
    normalizer: AudioNormalizer
    transcriber: Transcriber
    diarizer: Diarizer
    pii_redactor: PIIRedactor
    llm_provider: LLMProvider
    judge_llm_provider: LLMProvider
    embedder: Embedder


class BatchPipelineOrchestrator:
    def __init__(
        self,
        session: AsyncSession,
        settings: Settings,
        deps: PipelineDependencies,
    ) -> None:
        self._session = session
        self._settings = settings
        self._deps = deps

    async def _get_or_create_policy(self, org_id: uuid.UUID) -> OrgPolicy:
        policy = (
            await self._session.execute(sa.select(OrgPolicy).where(OrgPolicy.org_id == org_id))
        ).scalar_one_or_none()
        if policy is None:
            policy = OrgPolicy(org_id=org_id)
            self._session.add(policy)
            await self._session.flush()
        return policy

    async def _completed_stages(self, meeting_id: uuid.UUID) -> set[str]:
        stmt = sa.select(PipelineStageRun.stage).where(
            PipelineStageRun.meeting_id == meeting_id,
            PipelineStageRun.status == StageStatus.COMPLETED,
        )
        return {str(row) for row in (await self._session.execute(stmt)).scalars().all()}

    async def _record_llm_usage(
        self,
        *,
        org_id: uuid.UUID,
        meeting_id: uuid.UUID,
        job_id: uuid.UUID,
        agent_name: str,
        prompt_version: str,
        responses: list[LLMCompletionResponse],
    ) -> None:
        for resp in responses:
            self._session.add(
                LLMUsage(
                    org_id=org_id,
                    meeting_id=meeting_id,
                    job_id=job_id,
                    agent_name=agent_name,
                    provider=resp.provider,
                    model=resp.model,
                    prompt_version=prompt_version,
                    prompt_tokens=resp.prompt_tokens,
                    completion_tokens=resp.completion_tokens,
                    cost_usd=resp.cost_usd,
                    latency_ms=resp.latency_ms,
                )
            )
            add_llm_cost(str(org_id), resp.cost_usd)
        await self._session.flush()

    async def _latest_batch_transcript(self, meeting_id: uuid.UUID) -> Transcript | None:
        stmt = (
            sa.select(Transcript)
            .where(Transcript.meeting_id == meeting_id, Transcript.kind == TranscriptKind.BATCH)
            .order_by(Transcript.created_at.desc())
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def _load_segments(self, meeting_id: uuid.UUID) -> list[TranscriptSegment]:
        transcript = await self._latest_batch_transcript(meeting_id)
        if transcript is None:
            return []
        stmt = (
            sa.select(TranscriptSegment)
            .where(TranscriptSegment.transcript_id == transcript.id)
            .order_by(TranscriptSegment.sequence_num.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def _load_pii_map(self, meeting_id: uuid.UUID) -> dict[str, str]:
        stmt = sa.select(PIIMapping).where(PIIMapping.meeting_id == meeting_id)
        rows = (await self._session.execute(stmt)).scalars().all()
        if not rows:
            return {}
        key_provider = build_key_provider(self._settings)
        return {
            row.placeholder: key_provider.decrypt(
                EncryptedBlob(
                    ciphertext=row.ciphertext,
                    nonce=row.nonce,
                    wrapped_dek=row.wrapped_dek,
                    key_id=row.key_id,
                )
            )
            for row in rows
        }

    async def _run_stage(
        self,
        *,
        job: PipelineJob,
        meeting: Meeting,
        stage: str,
        already_completed: set[str],
        force: bool,
        runner: Any,
    ) -> None:
        if stage in already_completed and not force:
            self._session.add(
                PipelineStageRun(
                    job_id=job.id,
                    meeting_id=meeting.id,
                    stage=stage,
                    status=StageStatus.SKIPPED,
                    attempt=job.attempt,
                    duration_ms=0,
                    metadata_json={"reason": "already_completed"},
                )
            )
            await self._session.flush()
            return

        started_at = datetime.now(UTC)
        t0 = time.perf_counter()
        run = PipelineStageRun(
            job_id=job.id,
            meeting_id=meeting.id,
            stage=stage,
            status=StageStatus.RUNNING,
            attempt=job.attempt,
            started_at=started_at,
        )
        job.current_stage = stage
        self._session.add(run)
        await self._session.commit()

        logger.info(
            "pipeline_stage_started",
            job_id=str(job.id),
            meeting_id=str(meeting.id),
            stage=stage,
            attempt=job.attempt,
        )
        try:
            metadata = await runner()
            run.status = StageStatus.COMPLETED
            run.metadata_json = metadata or {}
            run.duration_ms = int((time.perf_counter() - t0) * 1000)
            run.completed_at = datetime.now(UTC)
            await self._session.commit()
            logger.info(
                "pipeline_stage_completed",
                job_id=str(job.id),
                meeting_id=str(meeting.id),
                stage=stage,
                duration_ms=run.duration_ms,
            )
        except Exception as exc:
            run.status = StageStatus.FAILED
            run.error_message = str(exc)
            run.duration_ms = int((time.perf_counter() - t0) * 1000)
            run.completed_at = datetime.now(UTC)
            logger.error(
                "pipeline_stage_failed",
                job_id=str(job.id),
                meeting_id=str(meeting.id),
                stage=stage,
                error=str(exc),
            )
            await self._session.commit()
            raise

    async def _stage_normalize(self, meeting: Meeting) -> dict[str, Any]:
        if not meeting.audio_storage_key:
            raise ValueError("Meeting has no uploaded audio")
        raw_bytes = await self._deps.storage.get_bytes(meeting.audio_storage_key)
        ext = meeting.audio_storage_key.rsplit(".", 1)[-1].lower()
        normalized = await self._deps.normalizer.normalize(raw_bytes, ext)
        norm_key = f"meetings/{meeting.org_id}/{meeting.id}/normalized.wav"
        await self._deps.storage.put_bytes(norm_key, normalized.wav_bytes, "audio/wav")
        meeting.normalized_audio_storage_key = norm_key
        meeting.duration_seconds = normalized.duration_seconds
        await self._session.flush()
        return {
            "normalized_key": norm_key,
            "duration_seconds": normalized.duration_seconds,
            "sample_rate": normalized.sample_rate,
            "channels": normalized.channels,
        }

    async def _stage_transcribe(
        self,
        meeting: Meeting,
        actor_user_id: uuid.UUID | None,
    ) -> dict[str, Any]:
        await transition_meeting_status(
            self._session,
            meeting,
            MeetingStatus.TRANSCRIBING,
            actor_user_id=actor_user_id,
            reason="stage:transcribe",
        )
        key = meeting.normalized_audio_storage_key or meeting.audio_storage_key
        if not key:
            raise ValueError("Meeting audio key missing for transcription")
        wav_bytes = await self._deps.storage.get_bytes(key)
        result = await self._deps.transcriber.transcribe(wav_bytes)

        batch_ids_subq = sa.select(Transcript.id).where(
            Transcript.meeting_id == meeting.id,
            Transcript.kind == TranscriptKind.BATCH,
        )
        await self._session.execute(
            sa.delete(TranscriptSegment).where(TranscriptSegment.transcript_id.in_(batch_ids_subq))
        )
        await self._session.execute(
            sa.delete(Transcript).where(
                Transcript.meeting_id == meeting.id,
                Transcript.kind == TranscriptKind.BATCH,
            )
        )
        await supersede_live_drafts(self._session, meeting.id)
        transcript = Transcript(
            meeting_id=meeting.id,
            kind=TranscriptKind.BATCH,
            language=result.language,
            model_name=result.model_name,
            diarization_status=DiarizationStatus.PENDING,
        )
        self._session.add(transcript)
        await self._session.flush()

        max_end_ms = 0
        for idx, seg in enumerate(result.segments):
            max_end_ms = max(max_end_ms, seg.end_ms)
            words_payload = [
                {
                    "word": w.word,
                    "start_ms": w.start_ms,
                    "end_ms": w.end_ms,
                    "probability": w.probability,
                }
                for w in seg.words
            ]
            self._session.add(
                TranscriptSegment(
                    transcript_id=transcript.id,
                    meeting_id=meeting.id,
                    speaker_label="Speaker",
                    start_ms=seg.start_ms,
                    end_ms=seg.end_ms,
                    text=seg.text,
                    words_json=words_payload,
                    confidence=seg.confidence,
                    sequence_num=idx,
                )
            )
        if max_end_ms > 0:
            meeting.duration_seconds = max(meeting.duration_seconds, (max_end_ms + 999) // 1000)
        await self._session.flush()
        return {
            "transcript_id": str(transcript.id),
            "language": result.language,
            "model_name": result.model_name,
            "segment_count": len(result.segments),
        }

    async def _stage_diarize(
        self,
        meeting: Meeting,
        actor_user_id: uuid.UUID | None,
    ) -> dict[str, Any]:
        await transition_meeting_status(
            self._session,
            meeting,
            MeetingStatus.DIARIZING,
            actor_user_id=actor_user_id,
            reason="stage:diarize",
        )
        transcript = await self._latest_batch_transcript(meeting.id)
        if transcript is None:
            raise ValueError("Transcript missing before diarization")
        key = meeting.normalized_audio_storage_key or meeting.audio_storage_key
        if not key:
            raise ValueError("Meeting audio key missing for diarization")
        wav_bytes = await self._deps.storage.get_bytes(key)
        diar = await self._deps.diarizer.diarize(wav_bytes)
        transcript.diarization_status = diar.status

        segments = await self._load_segments(meeting.id)
        all_words: list[WordTimestamp] = []
        for seg in segments:
            if seg.words_json:
                for raw in seg.words_json:
                    all_words.append(
                        WordTimestamp(
                            word=str(raw["word"]),
                            start_ms=int(raw["start_ms"]),
                            end_ms=int(raw["end_ms"]),
                            probability=float(raw.get("probability", 1.0)),
                        )
                    )
            else:
                tokens = seg.text.split()
                span = max(1, (seg.end_ms - seg.start_ms) // max(1, len(tokens)))
                for idx, tok in enumerate(tokens):
                    all_words.append(
                        WordTimestamp(
                            word=tok,
                            start_ms=seg.start_ms + idx * span,
                            end_ms=min(seg.end_ms, seg.start_ms + (idx + 1) * span),
                            probability=seg.confidence or 1.0,
                        )
                    )

        if diar.turns and all_words:
            aligned = align_words_to_turns(all_words, diar.turns, fallback_speaker="Speaker")
            grouped = group_words_into_segments(aligned)
            await self._session.execute(
                sa.delete(TranscriptSegment).where(TranscriptSegment.transcript_id == transcript.id)
            )
            speakers = {draft.speaker_label for draft in grouped}
            transcript.speaker_count = len(speakers)
            for idx, draft in enumerate(grouped):
                self._session.add(
                    TranscriptSegment(
                        transcript_id=transcript.id,
                        meeting_id=meeting.id,
                        speaker_label=draft.speaker_label,
                        start_ms=draft.start_ms,
                        end_ms=draft.end_ms,
                        text=draft.text,
                        confidence=draft.confidence,
                        sequence_num=idx,
                        words_json=[
                            {
                                "word": w.word,
                                "start_ms": w.start_ms,
                                "end_ms": w.end_ms,
                                "probability": w.probability,
                                "speaker_label": w.speaker_label,
                            }
                            for w in draft.words
                        ],
                    )
                )
        else:
            speakers = {seg.speaker_label for seg in segments} or {"Speaker"}
            transcript.speaker_count = len(speakers)

        await self._session.flush()
        return {
            "diarization_status": diar.status.value,
            "speaker_count": transcript.speaker_count,
            "error": diar.error_message,
        }

    async def _stage_guardrails(
        self,
        meeting: Meeting,
        policy: OrgPolicy,
        job: PipelineJob,
    ) -> dict[str, Any]:
        segments = await self._load_segments(meeting.id)
        await self._session.execute(
            sa.delete(PIIMapping).where(PIIMapping.meeting_id == meeting.id)
        )
        effective_mode = policy.pii_mode if policy.pii_redaction_enabled else PIIMode.OFF
        existing_mappings: dict[str, str] = {}
        quarantined_count = 0
        redacted_mappings_count = 0

        for seg in segments:
            inj = await detect_injection(
                seg.text,
                llm_provider=self._deps.llm_provider,
                use_llm_classifier=policy.injection_llm_classifier_enabled,
            )
            seg.is_quarantined = inj.is_injection
            seg.quarantine_reason = inj.reason
            if inj.is_injection:
                quarantined_count += 1

            redaction = self._deps.pii_redactor.redact(
                seg.text,
                entity_types=list(policy.redacted_entity_types),
                mode=effective_mode,
                existing_mappings=existing_mappings,
            )
            seg.redacted_text = redaction.redacted_text
            key_provider = build_key_provider(self._settings)
            for entry in redaction.mappings:
                existing_mappings[entry.placeholder] = entry.original_value
                blob = key_provider.encrypt(entry.original_value)
                self._session.add(
                    PIIMapping(
                        org_id=meeting.org_id,
                        meeting_id=meeting.id,
                        placeholder=entry.placeholder,
                        entity_type=entry.entity_type,
                        ciphertext=blob.ciphertext,
                        nonce=blob.nonce,
                        wrapped_dek=blob.wrapped_dek,
                        key_id=blob.key_id,
                    )
                )
                redacted_mappings_count += 1

        _ = job
        await self._session.flush()
        return {
            "pii_mode": effective_mode.value,
            "pii_mappings_created": redacted_mappings_count,
            "quarantined_segments": quarantined_count,
        }

    async def _stage_agents(
        self,
        meeting: Meeting,
        policy: OrgPolicy,
        job: PipelineJob,
        actor_user_id: uuid.UUID | None,
    ) -> dict[str, Any]:
        await transition_meeting_status(
            self._session,
            meeting,
            MeetingStatus.ANALYZING,
            actor_user_id=actor_user_id,
            reason="stage:agents",
        )
        segments = await self._load_segments(meeting.id)
        pii_map = await self._load_pii_map(meeting.id)
        eligible = [seg for seg in segments if not seg.is_quarantined]
        agent_segments = [
            AgentSegment(
                segment_id=str(seg.id),
                speaker_label=seg.speaker_label,
                start_ms=seg.start_ms,
                end_ms=seg.end_ms,
                text=seg.redacted_text if seg.redacted_text is not None else seg.text,
            )
            for seg in eligible
        ]
        duration_ms = meeting.duration_seconds * 1000
        seg_by_str = {str(seg.id): seg for seg in eligible}

        await self._session.execute(
            sa.delete(ActionItem).where(ActionItem.meeting_id == meeting.id)
        )
        await self._session.execute(sa.delete(Decision).where(Decision.meeting_id == meeting.id))
        await self._session.execute(
            sa.delete(OpenQuestion).where(OpenQuestion.meeting_id == meeting.id)
        )

        summary_out, sum_ver, sum_resps = await run_summarizer(
            self._deps.llm_provider, agent_segments
        )
        meeting.summary = restore_placeholders(summary_out.summary, pii_map)
        meeting.summary_prompt_version = sum_ver
        await self._record_llm_usage(
            org_id=meeting.org_id,
            meeting_id=meeting.id,
            job_id=job.id,
            agent_name="summarizer",
            prompt_version=sum_ver,
            responses=sum_resps,
        )

        actions, act_rej, act_ver, act_resps = await run_action_items_agent(
            self._deps.llm_provider, agent_segments, duration_ms
        )
        await self._record_llm_usage(
            org_id=meeting.org_id,
            meeting_id=meeting.id,
            job_id=job.id,
            agent_name="action_item",
            prompt_version=act_ver,
            responses=act_resps,
        )
        action_status = (
            ExtractedItemStatus.DRAFT
            if "action_item" in policy.require_approval_agents
            else ExtractedItemStatus.APPROVED
        )
        for item in actions:
            first_seg = seg_by_str.get(item.segment_ids[0])
            self._session.add(
                ActionItem(
                    org_id=meeting.org_id,
                    meeting_id=meeting.id,
                    transcript_segment_id=first_seg.id if first_seg else None,
                    segment_ids=item.segment_ids,
                    text=restore_placeholders(item.text, pii_map),
                    redacted_text=item.text,
                    assignee_name=(
                        restore_placeholders(item.assignee_name, pii_map)
                        if item.assignee_name
                        else None
                    ),
                    due_date=item.due_date,
                    timestamp_start_ms=item.timestamp_start_ms,
                    timestamp_end_ms=item.timestamp_end_ms,
                    source_quote=restore_placeholders(item.source_quote, pii_map),
                    redacted_source_quote=item.source_quote,
                    status=action_status,
                    prompt_version=act_ver,
                )
            )

        decisions, dec_rej, dec_ver, dec_resps = await run_decisions_agent(
            self._deps.llm_provider, agent_segments, duration_ms
        )
        await self._record_llm_usage(
            org_id=meeting.org_id,
            meeting_id=meeting.id,
            job_id=job.id,
            agent_name="decision",
            prompt_version=dec_ver,
            responses=dec_resps,
        )
        decision_status = (
            ExtractedItemStatus.DRAFT
            if "decision" in policy.require_approval_agents
            else ExtractedItemStatus.APPROVED
        )
        for dec_item in decisions:
            first_seg = seg_by_str.get(dec_item.segment_ids[0])
            self._session.add(
                Decision(
                    org_id=meeting.org_id,
                    meeting_id=meeting.id,
                    transcript_segment_id=first_seg.id if first_seg else None,
                    segment_ids=dec_item.segment_ids,
                    text=restore_placeholders(dec_item.text, pii_map),
                    redacted_text=dec_item.text,
                    rationale=(
                        restore_placeholders(dec_item.rationale, pii_map)
                        if dec_item.rationale
                        else None
                    ),
                    timestamp_start_ms=dec_item.timestamp_start_ms,
                    timestamp_end_ms=dec_item.timestamp_end_ms,
                    source_quote=restore_placeholders(dec_item.source_quote, pii_map),
                    redacted_source_quote=dec_item.source_quote,
                    status=decision_status,
                    prompt_version=dec_ver,
                )
            )

        questions, q_rej, q_ver, q_resps = await run_open_questions_agent(
            self._deps.llm_provider, agent_segments, duration_ms
        )
        await self._record_llm_usage(
            org_id=meeting.org_id,
            meeting_id=meeting.id,
            job_id=job.id,
            agent_name="open_question",
            prompt_version=q_ver,
            responses=q_resps,
        )
        question_status = (
            ExtractedItemStatus.DRAFT
            if "open_question" in policy.require_approval_agents
            else ExtractedItemStatus.APPROVED
        )
        for q_item in questions:
            first_seg = seg_by_str.get(q_item.segment_ids[0])
            self._session.add(
                OpenQuestion(
                    org_id=meeting.org_id,
                    meeting_id=meeting.id,
                    transcript_segment_id=first_seg.id if first_seg else None,
                    segment_ids=q_item.segment_ids,
                    text=restore_placeholders(q_item.text, pii_map),
                    redacted_text=q_item.text,
                    timestamp_start_ms=q_item.timestamp_start_ms,
                    timestamp_end_ms=q_item.timestamp_end_ms,
                    source_quote=restore_placeholders(q_item.source_quote, pii_map),
                    redacted_source_quote=q_item.source_quote,
                    status=question_status,
                    prompt_version=q_ver,
                )
            )

        sentiment_out, sent_ver, sent_resps = await run_sentiment_agent(
            self._deps.llm_provider, agent_segments
        )
        await self._record_llm_usage(
            org_id=meeting.org_id,
            meeting_id=meeting.id,
            job_id=job.id,
            agent_name="sentiment",
            prompt_version=sent_ver,
            responses=sent_resps,
        )
        meeting.overall_sentiment = sentiment_out.overall_label
        meeting.overall_sentiment_score = sentiment_out.overall_score
        for seg_sent in sentiment_out.segments:
            target = seg_by_str.get(seg_sent.segment_id)
            if target is not None:
                target.sentiment_label = seg_sent.label
                target.sentiment_score = seg_sent.score

        await self._session.flush()
        return {
            "action_items": len(actions),
            "action_items_rejected": len(act_rej),
            "decisions": len(decisions),
            "decisions_rejected": len(dec_rej),
            "open_questions": len(questions),
            "open_questions_rejected": len(q_rej),
            "overall_sentiment": sentiment_out.overall_label,
        }

    async def _all_items(
        self,
        meeting_id: uuid.UUID,
    ) -> list[tuple[str, ActionItem | Decision | OpenQuestion]]:
        items: list[tuple[str, ActionItem | Decision | OpenQuestion]] = []
        actions = (
            (
                await self._session.execute(
                    sa.select(ActionItem).where(ActionItem.meeting_id == meeting_id)
                )
            )
            .scalars()
            .all()
        )
        decisions = (
            (
                await self._session.execute(
                    sa.select(Decision).where(Decision.meeting_id == meeting_id)
                )
            )
            .scalars()
            .all()
        )
        questions = (
            (
                await self._session.execute(
                    sa.select(OpenQuestion).where(OpenQuestion.meeting_id == meeting_id)
                )
            )
            .scalars()
            .all()
        )
        for row_a in actions:
            items.append(("action_item", row_a))
        for row_d in decisions:
            items.append(("decision", row_d))
        for row_q in questions:
            items.append(("open_question", row_q))
        return items

    async def _stage_reviewer(
        self,
        meeting: Meeting,
        job: PipelineJob,
        actor_user_id: uuid.UUID | None,
    ) -> dict[str, Any]:
        await transition_meeting_status(
            self._session,
            meeting,
            MeetingStatus.REVIEWING,
            actor_user_id=actor_user_id,
            reason="stage:reviewer",
        )
        items = await self._all_items(meeting.id)
        reviewed = 0
        for item_type, item in items:
            safe_text = item.redacted_text if item.redacted_text is not None else item.text
            safe_span = (
                item.redacted_source_quote
                if item.redacted_source_quote is not None
                else item.source_quote
            )
            output, prompt_ver, resp = await run_reviewer(
                self._deps.llm_provider,
                item_type=item_type,
                item_text=safe_text,
                cited_span=safe_span,
            )
            item.review_verdict = output.verdict
            item.review_reason = output.reason
            await self._record_llm_usage(
                org_id=meeting.org_id,
                meeting_id=meeting.id,
                job_id=job.id,
                agent_name="reviewer",
                prompt_version=prompt_ver,
                responses=[resp],
            )
            reviewed += 1
        await self._session.flush()
        return {"reviewed_items": reviewed}

    async def _stage_judge(
        self,
        meeting: Meeting,
        policy: OrgPolicy,
        job: PipelineJob,
    ) -> dict[str, Any]:
        if not policy.judge_enabled:
            return {"skipped": True, "reason": "judge_disabled_by_policy"}
        items = await self._all_items(meeting.id)
        flagged = 0
        for item_type, item in items:
            safe_text = item.redacted_text if item.redacted_text is not None else item.text
            safe_span = (
                item.redacted_source_quote
                if item.redacted_source_quote is not None
                else item.source_quote
            )
            output, prompt_ver, resp = await run_judge(
                self._deps.judge_llm_provider,
                item_type=item_type,
                item_text=safe_text,
                cited_span=safe_span,
            )
            score = output.composite_score
            item.judge_faithfulness = output.faithfulness
            item.judge_specificity = output.specificity
            item.judge_completeness = output.completeness
            item.judge_score = score
            item.judge_rationale = output.rationale
            item.judge_model = resp.model
            item.judge_prompt_version = prompt_ver
            item.needs_review = score < policy.judge_threshold
            if item.needs_review:
                flagged += 1
            await self._record_llm_usage(
                org_id=meeting.org_id,
                meeting_id=meeting.id,
                job_id=job.id,
                agent_name="judge",
                prompt_version=prompt_ver,
                responses=[resp],
            )
        await self._session.flush()
        return {
            "judged_items": len(items),
            "flagged_needs_review": flagged,
            "threshold": policy.judge_threshold,
        }

    async def _stage_awaiting_approval(
        self,
        meeting: Meeting,
        actor_user_id: uuid.UUID | None,
    ) -> dict[str, Any]:
        await transition_meeting_status(
            self._session,
            meeting,
            MeetingStatus.AWAITING_APPROVAL,
            actor_user_id=actor_user_id,
            reason="stage:awaiting_approval",
        )
        return {"status": MeetingStatus.AWAITING_APPROVAL.value}

    async def run(
        self,
        meeting_id: uuid.UUID,
        *,
        actor_user_id: uuid.UUID | None = None,
        force: bool = False,
        job_id: uuid.UUID | None = None,
    ) -> PipelineJob:
        meeting = await self._session.get(Meeting, meeting_id)
        if meeting is None:
            raise ValueError(f"Meeting {meeting_id} not found")
        policy = await self._get_or_create_policy(meeting.org_id)
        prior_attempts = int(
            (
                await self._session.execute(
                    sa.select(sa.func.count())
                    .select_from(PipelineJob)
                    .where(PipelineJob.meeting_id == meeting_id)
                )
            ).scalar_one()
        )
        job = await self._session.get(PipelineJob, job_id) if job_id is not None else None
        if job is None:
            job = PipelineJob(
                org_id=meeting.org_id,
                meeting_id=meeting.id,
                status=PipelineJobStatus.RUNNING,
                attempt=prior_attempts + 1,
                started_at=datetime.now(UTC),
            )
            self._session.add(job)
        else:
            job.status = PipelineJobStatus.RUNNING
            job.started_at = datetime.now(UTC)
            job.error_message = None
        await self._session.commit()

        already_completed = set() if force else await self._completed_stages(meeting.id)
        if meeting.status == MeetingStatus.FAILED and force:
            await transition_meeting_status(
                self._session,
                meeting,
                MeetingStatus.UPLOADED,
                actor_user_id=actor_user_id,
                reason="force_retry",
            )
            await self._session.commit()

        stage_map = {
            "normalize": lambda: self._stage_normalize(meeting),
            "transcribe": lambda: self._stage_transcribe(meeting, actor_user_id),
            "diarize": lambda: self._stage_diarize(meeting, actor_user_id),
            "guardrails": lambda: self._stage_guardrails(meeting, policy, job),
            "agents": lambda: self._stage_agents(meeting, policy, job, actor_user_id),
            "reviewer": lambda: self._stage_reviewer(meeting, job, actor_user_id),
            "judge": lambda: self._stage_judge(meeting, policy, job),
            "awaiting_approval": lambda: self._stage_awaiting_approval(meeting, actor_user_id),
        }

        try:
            for stage in STAGE_ORDER:
                await self._run_stage(
                    job=job,
                    meeting=meeting,
                    stage=stage,
                    already_completed=already_completed,
                    force=force,
                    runner=stage_map[stage],
                )
            job.status = PipelineJobStatus.COMPLETED
            job.current_stage = "awaiting_approval"
            job.completed_at = datetime.now(UTC)
            await self._session.commit()
            return job
        except Exception as exc:
            job.status = PipelineJobStatus.FAILED
            job.error_message = str(exc)
            job.completed_at = datetime.now(UTC)
            if meeting.status != MeetingStatus.FAILED:
                await transition_meeting_status(
                    self._session,
                    meeting,
                    MeetingStatus.FAILED,
                    actor_user_id=actor_user_id,
                    reason=f"stage_failed:{job.current_stage}:{exc}",
                )
            await self._session.commit()
            raise

    async def finalize_meeting(
        self,
        meeting: Meeting,
        *,
        actor_user_id: uuid.UUID | None = None,
        request_id: str | None = None,
    ) -> int:
        embed_service = EmbeddingService(self._session, self._deps.embedder)
        count = await embed_service.embed_meeting(meeting)
        for _item_type, item in await self._all_items(meeting.id):
            item.is_finalized = True
        meeting.finalized_at = datetime.now(UTC)
        await transition_meeting_status(
            self._session,
            meeting,
            MeetingStatus.FINALIZED,
            actor_user_id=actor_user_id,
            reason="human_finalized",
            request_id=request_id,
        )
        await self._session.commit()
        return count
