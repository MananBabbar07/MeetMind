import hashlib
import time
import uuid

import sqlalchemy as sa
from fastapi import status
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.prompt_loader import load_prompt
from app.authz.permissions import OrgPermission
from app.authz.policies import has_org_permission
from app.config import Settings
from app.db.models.meeting import MeetingPermissionGrant, MeetingRole
from app.db.models.org import OrgRole
from app.db.models.pipeline import LLMUsage, PIIMapping
from app.db.models.policy import OrgPolicy, PIIMode
from app.db.models.qa import (
    QADelivery,
    QAMessage,
    QAMessageMeeting,
    QAQuestionSource,
    QASession,
)
from app.db.models.user import User
from app.embeddings.interface import Embedder
from app.errors import AppError
from app.guardrails.injection import wrap_untrusted_transcript
from app.guardrails.pii import PIIRedactor, restore_placeholders
from app.llm.interface import (
    LLMCompletionRequest,
    LLMMessage,
    LLMProvider,
    complete_structured,
)
from app.retrieval.query_builder import RetrievalFilter
from app.retrieval.reranker import RetrievedChunk
from app.retrieval.service import RetrievalService
from app.schemas.qa import QAAskRequest, QACitation
from app.security.encryption import EncryptedBlob, build_key_provider
from app.services.audit import AuditService
from app.services.quotas import QuotaService
from app.storage.interface import Storage
from app.voice.interface import VoiceClient

NOT_FOUND_TEXT = "Not found in your meetings."


class LLMAnswerOutput(BaseModel):
    answer: str = Field(min_length=1)
    insufficient_evidence: bool = False
    citations: list[QACitation] = Field(default_factory=list)


def _is_action_item_or_decision_query(question: str) -> bool:
    lower = question.lower()
    keywords = ("action item", "my tasks", "to-do", "todo", "decisions", "decided", "open question")
    return any(keyword in lower for keyword in keywords)


class QAService:
    def __init__(
        self,
        *,
        session: AsyncSession,
        redis: Redis,
        settings: Settings,
        embedder: Embedder,
        llm_provider: LLMProvider,
        pii_redactor: PIIRedactor,
        storage: Storage,
        voice_client: VoiceClient,
    ) -> None:
        self._session = session
        self._settings = settings
        self._retrieval = RetrievalService(session, embedder, settings)
        self._llm = llm_provider
        self._pii = pii_redactor
        self._storage = storage
        self._voice = voice_client
        self._quotas = QuotaService(session, redis, settings)
        self._audit = AuditService(session)

    async def _get_or_create_policy(self, org_id: uuid.UUID) -> OrgPolicy:
        policy = (
            await self._session.execute(sa.select(OrgPolicy).where(OrgPolicy.org_id == org_id))
        ).scalar_one_or_none()
        if policy is None:
            policy = OrgPolicy(org_id=org_id)
            self._session.add(policy)
            await self._session.flush()
        return policy

    async def _get_or_create_session(
        self,
        *,
        org_id: uuid.UUID,
        user: User,
        session_id: uuid.UUID | None,
        title: str,
    ) -> QASession:
        if session_id is not None:
            existing = (
                await self._session.execute(
                    sa.select(QASession).where(
                        QASession.id == session_id,
                        QASession.org_id == org_id,
                        QASession.user_id == user.id,
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                raise AppError(
                    code="QA_SESSION_NOT_FOUND",
                    message="Q&A session not found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            return existing
        qa_session = QASession(org_id=org_id, user_id=user.id, title=title[:120])
        self._session.add(qa_session)
        await self._session.flush()
        return qa_session

    async def _can_see_originals(
        self,
        *,
        org_id: uuid.UUID,
        org_role: OrgRole,
        user_id: uuid.UUID,
        meeting_ids: set[uuid.UUID],
    ) -> dict[uuid.UUID, bool]:
        if has_org_permission(org_role, OrgPermission.MEETING_ADMIN_ALL):
            return {mid: True for mid in meeting_ids}
        if not meeting_ids:
            return {}
        grants = (
            (
                await self._session.execute(
                    sa.select(MeetingPermissionGrant).where(
                        MeetingPermissionGrant.meeting_id.in_(meeting_ids),
                        MeetingPermissionGrant.user_id == user_id,
                    )
                )
            )
            .scalars()
            .all()
        )
        grant_map = {g.meeting_id: g.role for g in grants}
        _ = org_id
        return {
            mid: grant_map.get(mid) in (MeetingRole.OWNER, MeetingRole.EDITOR)
            for mid in meeting_ids
        }

    async def _load_pii_mappings(self, meeting_ids: set[uuid.UUID]) -> dict[str, str]:
        if not meeting_ids:
            return {}
        rows = (
            (
                await self._session.execute(
                    sa.select(PIIMapping).where(PIIMapping.meeting_id.in_(meeting_ids))
                )
            )
            .scalars()
            .all()
        )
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

    def _validate_citations(
        self,
        citations: list[QACitation],
        retrieved_map: dict[str, RetrievedChunk],
    ) -> bool:
        return all(cit.chunk_id in retrieved_map for cit in citations)

    async def _synthesize_tts(self, org_id: uuid.UUID, text: str) -> str:
        digest = hashlib.sha256(f"{org_id}:{text}".encode()).hexdigest()[:24]
        key = f"tts_cache/{org_id}/{digest}.wav"
        if not await self._storage.exists(key):
            wav = await self._voice.synthesize(text)
            await self._storage.put_bytes(key, wav, "audio/wav")
        return key

    async def ask(
        self,
        *,
        org_id: uuid.UUID,
        org_role: OrgRole,
        user: User,
        req: QAAskRequest,
        question_source: QAQuestionSource = QAQuestionSource.TEXT,
        voice_seconds: int = 0,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[QAMessage, str | None]:
        t0 = time.perf_counter()
        await self._quotas.check_and_consume(
            org_id,
            requests=1,
            voice_seconds=voice_seconds,
        )

        qa_session = await self._get_or_create_session(
            org_id=org_id,
            user=user,
            session_id=req.session_id,
            title=req.question,
        )
        policy = await self._get_or_create_policy(org_id)

        source_types = (
            ["action_item", "decision", "open_question", "transcript_chunk"]
            if _is_action_item_or_decision_query(req.question)
            else None
        )
        rf = RetrievalFilter(
            org_id=org_id,
            user_id=user.id,
            org_role=org_role,
            include_drafts=req.include_drafts,
            meeting_ids=req.meeting_ids,
            date_from=req.date_from,
            date_to=req.date_to,
            speaker=req.speaker,
            source_types=source_types,
        )
        retrieval = await self._retrieval.search(req.question, rf)
        chunks = retrieval.chunks
        retrieved_map = {chunk.chunk_id: chunk for chunk in chunks}

        meeting_uuids = {uuid.UUID(chunk.meeting_id) for chunk in chunks}
        originals_allowed = await self._can_see_originals(
            org_id=org_id,
            org_role=org_role,
            user_id=user.id,
            meeting_ids=meeting_uuids,
        )
        pii_map = await self._load_pii_mappings(meeting_uuids)
        effective_mode = policy.pii_mode if policy.pii_redaction_enabled else PIIMode.OFF
        working_map: dict[str, str] = dict(pii_map)

        chunk_lines: list[str] = []
        for chunk in chunks:
            redaction = self._pii.redact(
                chunk.content,
                entity_types=list(policy.redacted_entity_types),
                mode=effective_mode,
                existing_mappings=working_map,
            )
            for entry in redaction.mappings:
                working_map[entry.placeholder] = entry.original_value
            speaker = chunk.speaker_label or "unknown"
            chunk_lines.append(
                f"[chunk={chunk.chunk_id} meeting={chunk.meeting_id} "
                f"start={chunk.start_ms} end={chunk.end_ms} speaker={speaker}] "
                f"{redaction.redacted_text}"
            )

        llm_usage_id: uuid.UUID | None = None
        if not chunks:
            final_answer = NOT_FOUND_TEXT
            insufficient = True
            valid_citations: list[QACitation] = []
        else:
            system_prompt, prompt_version = load_prompt("qa", "v1")
            user_prompt = (
                f"Question: {req.question}\n\n"
                f"Retrieved evidence:\n{wrap_untrusted_transcript('\n'.join(chunk_lines))}"
            )
            messages = [
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=user_prompt),
            ]
            validated_output: LLMAnswerOutput | None = None
            last_resp = None
            for _attempt in range(2):
                out, resp = await complete_structured(
                    self._llm,
                    LLMCompletionRequest(messages=messages, agent_name="qa"),
                    LLMAnswerOutput,
                )
                last_resp = resp
                if out.insufficient_evidence or self._validate_citations(
                    out.citations, retrieved_map
                ):
                    validated_output = out
                    break
                messages.append(LLMMessage(role="assistant", content=out.model_dump_json()))
                messages.append(
                    LLMMessage(
                        role="user",
                        content=(
                            "One or more cited chunk_ids were not in the retrieved set. "
                            "Cite ONLY retrieved chunk_ids or set insufficient_evidence=true."
                        ),
                    )
                )

            if last_resp is not None:
                usage_row = LLMUsage(
                    org_id=org_id,
                    meeting_id=next(iter(meeting_uuids)) if len(meeting_uuids) == 1 else None,
                    job_id=None,
                    agent_name="qa",
                    provider=last_resp.provider,
                    model=last_resp.model,
                    prompt_version=prompt_version,
                    prompt_tokens=last_resp.prompt_tokens,
                    completion_tokens=last_resp.completion_tokens,
                    cost_usd=last_resp.cost_usd,
                    latency_ms=last_resp.latency_ms,
                )
                self._session.add(usage_row)
                await self._session.flush()
                llm_usage_id = usage_row.id

            if validated_output is None or validated_output.insufficient_evidence:
                final_answer = NOT_FOUND_TEXT
                insufficient = True
                valid_citations = []
            else:
                can_restore = all(originals_allowed.get(mid, False) for mid in meeting_uuids)
                final_answer = (
                    restore_placeholders(validated_output.answer, working_map)
                    if can_restore
                    else validated_output.answer
                )
                insufficient = False
                valid_citations = validated_output.citations

        tts_key: str | None = None
        tts_url: str | None = None
        if req.delivery == QADelivery.SPEECH:
            tts_key = await self._synthesize_tts(org_id, final_answer)
            cache_id = tts_key.rsplit("/", 1)[-1]
            tts_url = f"{self._settings.api_v1_prefix}/orgs/{org_id}/qa/tts/{cache_id}"

        latency_ms = int((time.perf_counter() - t0) * 1000)
        message = QAMessage(
            session_id=qa_session.id,
            org_id=org_id,
            user_id=user.id,
            question=req.question,
            question_source=question_source,
            answer=final_answer,
            insufficient_evidence=insufficient,
            citations_json=[cit.model_dump() for cit in valid_citations],
            retrieval_debug_json=dict(retrieval.debug),
            llm_usage_id=llm_usage_id,
            latency_ms=latency_ms,
            delivery=req.delivery,
            tts_storage_key=tts_key,
        )
        self._session.add(message)
        await self._session.flush()

        cited_meetings = {uuid.UUID(cit.meeting_id) for cit in valid_citations}
        for mid in cited_meetings:
            self._session.add(QAMessageMeeting(qa_message_id=message.id, meeting_id=mid))

        await self._audit.record(
            action="qa.asked",
            resource_type="qa_message",
            resource_id=message.id,
            org_id=org_id,
            actor_user_id=user.id,
            request_id=request_id,
            ip_address=ip_address,
            details={
                "source": question_source.value,
                "delivery": req.delivery.value,
                "citations": len(valid_citations),
                "insufficient_evidence": insufficient,
            },
        )
        await self._session.commit()
        return message, tts_url

    async def ask_voice(
        self,
        *,
        org_id: uuid.UUID,
        org_role: OrgRole,
        user: User,
        audio_bytes: bytes,
        filename: str,
        delivery: QADelivery,
        session_id: uuid.UUID | None = None,
        include_drafts: bool = False,
        request_id: str | None = None,
        ip_address: str | None = None,
    ) -> tuple[QAMessage, str | None]:
        stt = await self._voice.transcribe(audio_bytes, filename)
        req = QAAskRequest(
            question=stt.text,
            session_id=session_id,
            delivery=delivery,
            include_drafts=include_drafts,
        )
        return await self.ask(
            org_id=org_id,
            org_role=org_role,
            user=user,
            req=req,
            question_source=QAQuestionSource.VOICE,
            voice_seconds=stt.duration_seconds,
            request_id=request_id,
            ip_address=ip_address,
        )

    async def list_sessions(self, org_id: uuid.UUID, user_id: uuid.UUID) -> list[QASession]:
        stmt = (
            sa.select(QASession)
            .where(QASession.org_id == org_id, QASession.user_id == user_id)
            .order_by(QASession.updated_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def get_session_messages(
        self,
        org_id: uuid.UUID,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
    ) -> tuple[QASession, list[QAMessage]]:
        qa_session = (
            await self._session.execute(
                sa.select(QASession).where(
                    QASession.id == session_id,
                    QASession.org_id == org_id,
                    QASession.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if qa_session is None:
            raise AppError(
                code="QA_SESSION_NOT_FOUND",
                message="Q&A session not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        messages = list(
            (
                await self._session.execute(
                    sa.select(QAMessage)
                    .where(QAMessage.session_id == qa_session.id)
                    .order_by(QAMessage.created_at.asc())
                )
            )
            .scalars()
            .all()
        )
        return qa_session, messages

    async def delete_session(
        self,
        org_id: uuid.UUID,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
    ) -> None:
        qa_session = (
            await self._session.execute(
                sa.select(QASession).where(
                    QASession.id == session_id,
                    QASession.org_id == org_id,
                    QASession.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if qa_session is None:
            raise AppError(
                code="QA_SESSION_NOT_FOUND",
                message="Q&A session not found",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        await self._session.delete(qa_session)
        await self._session.commit()
