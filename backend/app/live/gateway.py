import asyncio
import json
import time
from contextlib import suppress
from datetime import UTC, datetime

import sqlalchemy as sa
from fastapi import WebSocket, WebSocketDisconnect
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.permissions import MeetingPermission
from app.authz.policies import has_meeting_permission
from app.config import Settings
from app.db.models.consent import ConsentSource
from app.db.models.meeting import Meeting, MeetingPermissionGrant
from app.db.models.org import Membership
from app.db.models.policy import OrgPolicy
from app.db.models.quota import OrgQuota
from app.db.models.user import User
from app.embeddings.factory import build_embedder
from app.errors import AppError
from app.guardrails.pii import build_pii_redactor
from app.live.chunks import persist_pcm_chunk
from app.live.handoff import complete_live_handoff
from app.live.intelligence import run_live_agent_cycle
from app.live.protocol import (
    AckMessage,
    AudioFrame,
    AuthMessage,
    CaptionFinalMessage,
    CaptionPartialMessage,
    DegradedMessage,
    ErrorMessage,
    QAAnswerMessage,
    QuestionMessage,
    RefreshMessage,
    SessionResumedMessage,
    StartMessage,
    StatusMessage,
    StopMessage,
    channel_name,
    decode_audio_frame,
    parse_client_message,
    speaker_for_channel,
)
from app.live.stabilizer import StablePrefixFinalizer
from app.live.state import LiveSessionState, LiveStateStore
from app.live.transcriber import LiveTranscriber
from app.live.transcript_store import LiveDraftStore
from app.llm.factory import build_judge_llm_provider, build_llm_provider
from app.observability.metrics import (
    observe_caption_latency_ms,
    set_active_live_sessions,
    set_live_queue_depth,
)
from app.pipeline.orchestrator import PipelineDependencies
from app.schemas.qa import QAAskRequest
from app.security.token_store import TokenStore
from app.security.tokens import decode_token
from app.services.audit import AuditService
from app.services.consent import ConsentService
from app.services.qa import QAService
from app.services.quotas import QuotaService
from app.storage.interface import Storage
from app.voice.factory import build_voice_client


async def _send_model(ws: WebSocket, model: object) -> None:
    payload = model.model_dump(mode="json") if hasattr(model, "model_dump") else model
    await ws.send_text(json.dumps(payload))


async def _authenticate_token(
    *,
    token: str,
    session: AsyncSession,
    redis: Redis,
    settings: Settings,
) -> User | None:
    try:
        claims = decode_token(token, settings, "access")
    except AppError:
        return None
    store = TokenStore(redis)
    if await store.is_access_token_revoked(claims.jti):
        return None
    return (
        await session.execute(sa.select(User).where(User.id == claims.sub, User.is_active))
    ).scalar_one_or_none()


class LiveGateway:
    def __init__(
        self,
        *,
        websocket: WebSocket,
        session: AsyncSession,
        redis: Redis,
        settings: Settings,
        storage: Storage,
        transcriber: LiveTranscriber,
        pipeline_deps: PipelineDependencies,
        sync_handoff: bool = False,
    ) -> None:
        self._ws = websocket
        self._session = session
        self._redis = redis
        self._settings = settings
        self._storage = storage
        self._transcriber = transcriber
        self._deps = pipeline_deps
        self._sync_handoff = sync_handoff
        self._store = LiveStateStore(redis, ttl_seconds=settings.live_state_ttl_seconds)

    async def handle(self) -> None:
        await self._ws.accept()
        set_active_live_sessions(1)
        user: User | None = None
        meeting: Meeting | None = None
        membership: Membership | None = None
        policy: OrgPolicy | None = None
        state: LiveSessionState | None = None
        queue: asyncio.Queue[AudioFrame] = asyncio.Queue(
            maxsize=self._settings.live_queue_max_frames
        )
        pcm_buffer = bytearray()
        persist_buffer = bytearray()
        chunk_index = 0
        finalizer = StablePrefixFinalizer(min_stable_hits=1)
        window_seconds = self._settings.live_window_seconds
        worker_task: asyncio.Task[None] | None = None
        db_lock = asyncio.Lock()
        stopped_cleanly = False
        audit = AuditService(self._session)
        draft_store = LiveDraftStore(self._session, self._settings.whisper_live_model)

        async def flush_pcm_chunk() -> None:
            nonlocal chunk_index
            if not persist_buffer or meeting is None or state is None:
                return
            data = bytes(persist_buffer)
            persist_buffer.clear()
            key = await persist_pcm_chunk(
                self._storage,
                meeting.org_id,
                meeting.id,
                chunk_index,
                data,
            )
            chunk_index += 1
            state.chunk_keys.append(key)
            await self._store.save(state)

        async def run_agent_if_due(force: bool = False) -> None:
            if meeting is None or state is None or policy is None:
                return
            interval_ms = max(1, self._settings.live_agent_interval_seconds) * 1000
            if not force and (state.cursor_ms - state.last_agent_ms) < interval_ms:
                return
            if not state.recent_captions:
                return
            state.last_agent_ms = state.cursor_ms
            emitted_set = set(state.emitted_candidate_keys)
            candidates = await run_live_agent_cycle(
                llm_provider=build_llm_provider(self._settings),
                judge_provider=build_judge_llm_provider(self._settings),
                pii_redactor=build_pii_redactor(self._settings.pii_backend),
                policy=policy,
                captions=state.recent_captions[-20:],
                already_emitted=emitted_set,
            )
            state.emitted_candidate_keys = list(emitted_set)
            await self._store.save(state)
            for cand in candidates:
                await _send_model(self._ws, cand)

        async def consume_frame(frame: AudioFrame) -> None:
            nonlocal window_seconds
            if meeting is None or state is None:
                return
            pcm_buffer.extend(frame.pcm16)
            persist_buffer.extend(frame.pcm16)
            chunk_threshold = 16000 * 2 * self._settings.live_chunk_persist_seconds
            if len(persist_buffer) >= chunk_threshold:
                await flush_pcm_chunk()

            bytes_per_sec = 32000
            if len(pcm_buffer) < bytes_per_sec:
                return
            max_buf = bytes_per_sec * window_seconds
            if len(pcm_buffer) > max_buf:
                del pcm_buffer[:-max_buf]
            window_bytes = bytes(pcm_buffer)
            t0 = time.perf_counter()
            result = await self._transcriber.transcribe_window(window_bytes, sample_rate=16000)
            observe_caption_latency_ms((time.perf_counter() - t0) * 1000.0)
            set_live_queue_depth(queue.qsize())
            update = finalizer.push(result)
            speaker = speaker_for_channel(frame.channel)
            chan = channel_name(frame.channel)
            start_ms = state.cursor_ms
            end_ms = state.cursor_ms + max(500, result.duration_ms)
            if update.final_text:
                state.caption_sequence += 1
                state.cursor_ms = end_ms
                async with db_lock:
                    await draft_store.append_segment(
                        meeting_id=meeting.id,
                        speaker_label=speaker,
                        start_ms=start_ms,
                        end_ms=end_ms,
                        text=update.final_text,
                        sequence_num=state.caption_sequence,
                    )
                    await self._session.commit()
                state.recent_captions.append(
                    {
                        "speaker": speaker,
                        "channel": chan,
                        "start_ms": start_ms,
                        "end_ms": end_ms,
                        "text": update.final_text,
                    }
                )
                state.recent_captions = state.recent_captions[-40:]
                await self._store.save(state)
                await _send_model(
                    self._ws,
                    CaptionFinalMessage(
                        speaker=speaker,
                        channel=chan,
                        start_ms=start_ms,
                        end_ms=end_ms,
                        text=update.final_text,
                        sequence_num=state.caption_sequence,
                    ),
                )
                await run_agent_if_due(force=False)
            elif update.partial_text:
                await _send_model(
                    self._ws,
                    CaptionPartialMessage(
                        speaker=speaker,
                        channel=chan,
                        start_ms=start_ms,
                        end_ms=end_ms,
                        text=update.partial_text,
                    ),
                )

        async def worker_loop() -> None:
            while True:
                frame = await queue.get()
                try:
                    await consume_frame(frame)
                finally:
                    queue.task_done()

        try:
            while True:
                raw_msg = await self._ws.receive()
                if raw_msg.get("type") == "websocket.disconnect":
                    break
                if raw_msg.get("bytes") is not None:
                    if user is None or meeting is None or state is None:
                        await _send_model(
                            self._ws,
                            ErrorMessage(
                                code="AUTH_REQUIRED",
                                message="Authenticate and start session before sending audio",
                            ),
                        )
                        continue
                    try:
                        frame = decode_audio_frame(raw_msg["bytes"])
                    except ValueError as exc:
                        await _send_model(
                            self._ws, ErrorMessage(code="INVALID_FRAME", message=str(exc))
                        )
                        continue
                    if frame.seq <= state.last_seq:
                        continue
                    state.last_seq = frame.seq
                    await self._store.save(state)
                    if queue.qsize() >= int(self._settings.live_queue_max_frames * 0.8):
                        window_seconds = min(
                            self._settings.live_max_window_seconds,
                            window_seconds * 2,
                        )
                        state.window_seconds = window_seconds
                        await _send_model(
                            self._ws,
                            DegradedMessage(
                                reason="queue_backpressure",
                                window_seconds=window_seconds,
                                queue_depth=queue.qsize(),
                            ),
                        )
                    if queue.full():
                        with suppress(asyncio.QueueEmpty):
                            queue.get_nowait()
                            queue.task_done()
                    queue.put_nowait(frame)
                    continue

                raw_text = raw_msg.get("text")
                if raw_text is None:
                    continue
                try:
                    payload = json.loads(raw_text)
                    if not isinstance(payload, dict):
                        raise ValueError("Message must be a JSON object")
                    parsed = parse_client_message(payload)
                except Exception as exc:
                    await _send_model(
                        self._ws, ErrorMessage(code="INVALID_FRAME", message=str(exc))
                    )
                    continue

                if isinstance(parsed, AuthMessage):
                    authed = await _authenticate_token(
                        token=parsed.token,
                        session=self._session,
                        redis=self._redis,
                        settings=self._settings,
                    )
                    if authed is None:
                        await _send_model(
                            self._ws,
                            ErrorMessage(code="AUTH_FAILED", message="Invalid or revoked token"),
                        )
                        await self._ws.close(code=4401)
                        return
                    user = authed
                    await _send_model(self._ws, StatusMessage(state="authenticated"))
                    continue

                if user is None:
                    await _send_model(
                        self._ws,
                        ErrorMessage(code="AUTH_REQUIRED", message="First message must be auth"),
                    )
                    await self._ws.close(code=4401)
                    return

                if isinstance(parsed, RefreshMessage):
                    refreshed = await _authenticate_token(
                        token=parsed.token,
                        session=self._session,
                        redis=self._redis,
                        settings=self._settings,
                    )
                    if refreshed is None or refreshed.id != user.id:
                        await _send_model(
                            self._ws,
                            ErrorMessage(code="AUTH_FAILED", message="Token refresh rejected"),
                        )
                        await self._ws.close(code=4401)
                        return
                    await _send_model(
                        self._ws,
                        StatusMessage(
                            state="refreshed",
                            meeting_id=str(meeting.id) if meeting else None,
                        ),
                    )
                    continue

                if isinstance(parsed, StartMessage):
                    found_meeting = (
                        await self._session.execute(
                            sa.select(Meeting).where(Meeting.id == parsed.meeting_id)
                        )
                    ).scalar_one_or_none()
                    if found_meeting is None:
                        await _send_model(
                            self._ws,
                            ErrorMessage(code="MEETING_NOT_FOUND", message="Meeting not found"),
                        )
                        continue
                    found_membership = (
                        await self._session.execute(
                            sa.select(Membership).where(
                                Membership.org_id == found_meeting.org_id,
                                Membership.user_id == user.id,
                            )
                        )
                    ).scalar_one_or_none()
                    if found_membership is None:
                        await _send_model(
                            self._ws,
                            ErrorMessage(code="FORBIDDEN", message="Not an org member"),
                        )
                        continue
                    grant = (
                        await self._session.execute(
                            sa.select(MeetingPermissionGrant).where(
                                MeetingPermissionGrant.meeting_id == found_meeting.id,
                                MeetingPermissionGrant.user_id == user.id,
                            )
                        )
                    ).scalar_one_or_none()
                    if not has_meeting_permission(
                        found_membership.role,
                        grant.role if grant else None,
                        MeetingPermission.EDIT,
                    ):
                        await _send_model(
                            self._ws,
                            ErrorMessage(
                                code="FORBIDDEN", message="Insufficient meeting permissions"
                            ),
                        )
                        continue

                    policy = (
                        await self._session.execute(
                            sa.select(OrgPolicy).where(OrgPolicy.org_id == found_meeting.org_id)
                        )
                    ).scalar_one_or_none() or OrgPolicy(org_id=found_meeting.org_id)

                    consent_svc = ConsentService(self._session)
                    if parsed.consent_notice_version.strip():
                        await consent_svc.record(
                            org_id=found_meeting.org_id,
                            meeting_id=found_meeting.id,
                            user_id=user.id,
                            notice_version=parsed.consent_notice_version.strip(),
                            source=ConsentSource.LIVE,
                        )
                        await self._session.commit()
                    try:
                        await consent_svc.ensure_consent(
                            found_meeting.org_id,
                            found_meeting.id,
                            source=ConsentSource.LIVE,
                        )
                    except AppError as exc:
                        await _send_model(
                            self._ws, ErrorMessage(code=exc.code, message=exc.message)
                        )
                        continue

                    quota_row = (
                        await self._session.execute(
                            sa.select(OrgQuota).where(OrgQuota.org_id == found_meeting.org_id)
                        )
                    ).scalar_one_or_none()
                    max_conc = (
                        quota_row.max_concurrent_live_sessions
                        if quota_row is not None
                        else self._settings.default_org_max_concurrent_live_sessions
                    )
                    claimed = await self._store.claim_slot(
                        found_meeting.org_id,
                        found_meeting.id,
                        max_conc,
                    )
                    if not claimed:
                        await _send_model(
                            self._ws,
                            ErrorMessage(
                                code="CONCURRENCY_LIMIT",
                                message="Maximum concurrent live sessions reached for org",
                            ),
                        )
                        continue

                    try:
                        quotas = QuotaService(self._session, self._redis, self._settings)
                        await quotas.check_and_consume(
                            found_meeting.org_id,
                            requests=1,
                            meeting_minutes=1,
                        )
                    except AppError as exc:
                        await self._store.release_slot(found_meeting.org_id, found_meeting.id)
                        await _send_model(
                            self._ws, ErrorMessage(code=exc.code, message=exc.message)
                        )
                        continue

                    meeting = found_meeting
                    membership = found_membership
                    if meeting.started_at is None:
                        meeting.started_at = datetime.now(UTC)
                    prior = await self._store.load(meeting.id)
                    if prior is not None and parsed.last_seq > 0:
                        state = prior
                        chunk_index = len(state.chunk_keys)
                        await _send_model(
                            self._ws,
                            SessionResumedMessage(
                                meeting_id=str(meeting.id),
                                last_seq=state.last_seq,
                                cursor_ms=state.cursor_ms,
                            ),
                        )
                    else:
                        state = LiveSessionState(
                            meeting_id=str(meeting.id),
                            org_id=str(meeting.org_id),
                            user_id=str(user.id),
                            window_seconds=self._settings.live_window_seconds,
                        )
                        await self._store.save(state)
                        await audit.record(
                            action="live.session_started",
                            resource_type="meeting",
                            resource_id=meeting.id,
                            org_id=meeting.org_id,
                            actor_user_id=user.id,
                            details={"consent_notice_version": parsed.consent_notice_version},
                        )
                        await self._session.commit()
                        await _send_model(
                            self._ws,
                            StatusMessage(state="recording", meeting_id=str(meeting.id)),
                        )
                    worker_task = asyncio.create_task(worker_loop())
                    continue

                if isinstance(parsed, AckMessage):
                    if state is not None:
                        state.acked_seq = max(state.acked_seq, parsed.last_seq)
                        await self._store.save(state)
                    continue

                if isinstance(parsed, QuestionMessage):
                    if meeting is None or membership is None:
                        await _send_model(
                            self._ws,
                            ErrorMessage(code="SESSION_NOT_STARTED", message="Start session first"),
                        )
                        continue
                    async with db_lock:
                        qa_service = QAService(
                            session=self._session,
                            redis=self._redis,
                            settings=self._settings,
                            storage=self._storage,
                            embedder=build_embedder(self._settings),
                            llm_provider=build_llm_provider(self._settings),
                            pii_redactor=build_pii_redactor(self._settings.pii_backend),
                            voice_client=build_voice_client(self._settings),
                        )
                        qa_msg, _tts = await qa_service.ask(
                            org_id=meeting.org_id,
                            user=user,
                            org_role=membership.role,
                            req=QAAskRequest(question=parsed.text, delivery="text"),
                        )
                    await _send_model(
                        self._ws,
                        QAAnswerMessage(
                            question=parsed.text,
                            answer=qa_msg.answer,
                            citations=list(qa_msg.citations_json),
                            delivery="text",
                        ),
                    )
                    continue

                if isinstance(parsed, StopMessage):
                    stopped_cleanly = True
                    if worker_task is not None:
                        await queue.join()
                        worker_task.cancel()
                        with suppress(asyncio.CancelledError):
                            await worker_task
                    tail = finalizer.flush()
                    if tail and meeting is not None and state is not None:
                        state.caption_sequence += 1
                        await draft_store.append_segment(
                            meeting_id=meeting.id,
                            speaker_label="You",
                            start_ms=state.cursor_ms,
                            end_ms=state.cursor_ms + 1000,
                            text=tail,
                            sequence_num=state.caption_sequence,
                        )
                        state.recent_captions.append(
                            {
                                "speaker": "You",
                                "channel": "mic",
                                "start_ms": state.cursor_ms,
                                "end_ms": state.cursor_ms + 1000,
                                "text": tail,
                            }
                        )
                        await self._session.commit()
                    await run_agent_if_due(force=True)
                    await flush_pcm_chunk()
                    if meeting is not None and state is not None:
                        await self._store.release_slot(meeting.org_id, meeting.id)
                        await complete_live_handoff(
                            session=self._session,
                            redis=self._redis,
                            settings=self._settings,
                            storage=self._storage,
                            deps=self._deps,
                            org_id=meeting.org_id,
                            meeting_id=meeting.id,
                            actor_user_id=user.id,
                            chunk_keys=state.chunk_keys,
                            run_sync=self._sync_handoff,
                        )
                        await audit.record(
                            action="live.session_stopped",
                            resource_type="meeting",
                            resource_id=meeting.id,
                            org_id=meeting.org_id,
                            actor_user_id=user.id,
                        )
                        await self._session.commit()
                        await _send_model(
                            self._ws,
                            StatusMessage(state="handoff_enqueued", meeting_id=str(meeting.id)),
                        )
                    await self._ws.close(code=1000)
                    return
        except WebSocketDisconnect:
            pass
        finally:
            set_active_live_sessions(-1)
            if worker_task is not None and not worker_task.done():
                worker_task.cancel()
                with suppress(asyncio.CancelledError):
                    await worker_task
            if not stopped_cleanly and meeting is not None and state is not None:
                await flush_pcm_chunk()
                await self._store.save(state)
