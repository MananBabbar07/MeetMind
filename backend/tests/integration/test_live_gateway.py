import json
import uuid
from collections.abc import AsyncIterator

import sqlalchemy as sa
from fastapi.testclient import TestClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.deps import get_app_settings
from app.api.routes.live import get_live_transcriber
from app.api.routes.pipeline import get_pipeline_dependencies, get_storage
from app.cache.redis import get_redis
from app.config import Settings, get_settings
from app.db.models.pipeline import Transcript, TranscriptKind
from app.db.models.policy import OrgPolicy
from app.db.models.quota import OrgQuota
from app.db.session import get_db_session
from app.embeddings.hash_embedder import HashEmbedder
from app.guardrails.pii import RegexPIIRedactor
from app.live.protocol import CHANNEL_MIC, CHANNEL_TAB, encode_audio_frame
from app.live.transcriber import FakeLiveTranscriber
from app.llm.fake import FakeLLMProvider
from app.main import create_app
from app.pipeline.audio import WavPassThroughNormalizer
from app.pipeline.diarize import StubDiarizer
from app.pipeline.orchestrator import PipelineDependencies
from app.pipeline.transcribe import StubTranscriber
from app.storage.local import LocalStorage
from tests.conftest import TEST_DATABASE_URL, TEST_REDIS_URL, TRUNCATE_SQL


async def _reset_state() -> None:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(sa.text(TRUNCATE_SQL))
    await engine.dispose()
    rc = Redis.from_url(TEST_REDIS_URL, decode_responses=True)
    await rc.flushdb()
    await rc.aclose()


def _build_ws_app(
    settings: Settings,
    storage: LocalStorage,
    transcriber: FakeLiveTranscriber,
) -> TestClient:
    app = create_app(settings)
    deps = PipelineDependencies(
        storage=storage,
        normalizer=WavPassThroughNormalizer(),
        transcriber=StubTranscriber(),
        diarizer=StubDiarizer(),
        pii_redactor=RegexPIIRedactor(),
        llm_provider=FakeLLMProvider(),
        judge_llm_provider=FakeLLMProvider(),
        embedder=HashEmbedder(),
    )

    async def override_db() -> AsyncIterator[AsyncSession]:
        engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
        factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        async with factory() as session:
            yield session
        await engine.dispose()

    async def override_redis() -> AsyncIterator[Redis]:
        rc = Redis.from_url(TEST_REDIS_URL, decode_responses=True)
        try:
            yield rc
        finally:
            await rc.aclose()

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_live_transcriber] = lambda: transcriber
    app.dependency_overrides[get_pipeline_dependencies] = lambda: deps
    return TestClient(app)


def _setup_owner_org_meeting(tc: TestClient, email: str, slug: str) -> tuple[str, str, str]:
    reg = tc.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Live Owner", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    token = reg.json()["tokens"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    org_id = tc.post(
        "/api/v1/orgs",
        headers=headers,
        json={"name": f"Org {slug}", "slug": slug},
    ).json()["id"]
    meeting_id = tc.post(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=headers,
        json={"title": "Live Session", "consent_recorded": False},
    ).json()["id"]
    return token, org_id, meeting_id


async def test_live_gateway_auth_refresh_malformed_and_consent(
    test_settings: Settings,
    tmp_path: object,
) -> None:
    await _reset_state()
    storage = LocalStorage(str(tmp_path))
    tc = _build_ws_app(test_settings, storage, FakeLiveTranscriber())
    token, _org_id, meeting_id = _setup_owner_org_meeting(tc, "live1@example.com", "live-org-1")

    with tc.websocket_connect("/api/v1/live/ws") as ws:
        ws.send_text(json.dumps({"type": "ack", "last_seq": 1}))
        err = ws.receive_json()
        assert err["code"] == "AUTH_REQUIRED"

    with tc.websocket_connect("/api/v1/live/ws") as ws:
        ws.send_text("not-json")
        assert ws.receive_json()["code"] == "INVALID_FRAME"
        ws.send_text(json.dumps({"type": "auth", "token": token}))
        assert ws.receive_json()["state"] == "authenticated"
        ws.send_text(json.dumps({"type": "refresh", "token": token}))
        assert ws.receive_json()["state"] == "refreshed"
        ws.send_text(
            json.dumps(
                {
                    "type": "start",
                    "meeting_id": meeting_id,
                    "consent_notice_version": "",
                }
            )
        )
        assert ws.receive_json()["code"] == "CONSENT_REQUIRED"


async def test_live_full_session_resume_qa_and_handoff(
    test_settings: Settings,
    tmp_path: object,
) -> None:
    await _reset_state()
    live_settings = test_settings.model_copy(
        update={
            "live_agent_interval_seconds": 1,
            "live_chunk_persist_seconds": 1,
            "live_queue_max_frames": 2,
        }
    )
    storage = LocalStorage(str(tmp_path))
    transcriber = FakeLiveTranscriber(
        [
            "We decided to ship the live gateway on Tuesday",
            "We decided to ship the live gateway on Tuesday afternoon",
        ]
    )
    tc = _build_ws_app(live_settings, storage, transcriber)
    token, org_id, meeting_id = _setup_owner_org_meeting(tc, "live2@example.com", "live-org-2")

    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        policy = (
            await session.execute(sa.select(OrgPolicy).where(OrgPolicy.org_id == uuid.UUID(org_id)))
        ).scalar_one()
        policy.live_confidence_threshold = 0.0
        await session.commit()

    pcm_1s = b"\x02\x00" * 16000
    events: list[dict[str, object]] = []
    with tc.websocket_connect("/api/v1/live/ws") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": token}))
        assert ws.receive_json()["state"] == "authenticated"
        ws.send_text(
            json.dumps(
                {
                    "type": "start",
                    "meeting_id": meeting_id,
                    "consent_notice_version": "2026-01",
                }
            )
        )
        assert ws.receive_json()["state"] == "recording"

        ws.send_bytes(b"\x00\x01")
        assert ws.receive_json()["code"] == "INVALID_FRAME"

        ws.send_bytes(encode_audio_frame(1, CHANNEL_MIC, pcm_1s))
        ws.send_bytes(encode_audio_frame(2, CHANNEL_TAB, pcm_1s))
        ws.send_text(json.dumps({"type": "ack", "last_seq": 2}))
        ws.send_text(json.dumps({"type": "question", "text": "What did we decide?"}))
        ws.send_text(json.dumps({"type": "stop"}))

        for _ in range(30):
            msg = ws.receive_json()
            events.append(msg)
            if msg.get("type") == "status" and msg.get("state") == "handoff_enqueued":
                break

    types = {e["type"] for e in events}
    assert "qa_answer" in types
    assert "status" in types
    assert any(e.get("type") in ("caption_partial", "caption_final") for e in events)
    candidates = [e for e in events if e.get("type") == "item_candidate"]
    assert all(c.get("advisory_only") is True for c in candidates)

    async with factory() as session:
        transcripts = (
            (
                await session.execute(
                    sa.select(Transcript).where(Transcript.meeting_id == uuid.UUID(meeting_id))
                )
            )
            .scalars()
            .all()
        )
        kinds = {t.kind for t in transcripts}
        assert TranscriptKind.BATCH in kinds
        for t in transcripts:
            if t.kind == TranscriptKind.LIVE:
                assert t.is_superseded is True
    await engine.dispose()

    with tc.websocket_connect("/api/v1/live/ws") as ws2:
        ws2.send_text(json.dumps({"type": "auth", "token": token}))
        assert ws2.receive_json()["state"] == "authenticated"
        ws2.send_text(
            json.dumps(
                {
                    "type": "start",
                    "meeting_id": meeting_id,
                    "consent_notice_version": "2026-01",
                    "last_seq": 2,
                }
            )
        )
        resumed = ws2.receive_json()
        assert resumed["type"] == "session_resumed"
        assert resumed["last_seq"] >= 2


async def test_live_concurrency_limit(
    test_settings: Settings,
    tmp_path: object,
) -> None:
    await _reset_state()
    storage = LocalStorage(str(tmp_path))
    tc = _build_ws_app(test_settings, storage, FakeLiveTranscriber())
    token, org_id, meeting_id = _setup_owner_org_meeting(tc, "live3@example.com", "live-org-3")

    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        quota = (
            await session.execute(sa.select(OrgQuota).where(OrgQuota.org_id == uuid.UUID(org_id)))
        ).scalar_one()
        quota.max_concurrent_live_sessions = 1
        await session.commit()
    await engine.dispose()

    headers = {"Authorization": f"Bearer {token}"}
    m2 = tc.post(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=headers,
        json={"title": "Second Live", "consent_recorded": False},
    ).json()["id"]

    with (
        tc.websocket_connect("/api/v1/live/ws") as ws1,
        tc.websocket_connect("/api/v1/live/ws") as ws2,
    ):
        ws1.send_text(json.dumps({"type": "auth", "token": token}))
        assert ws1.receive_json()["state"] == "authenticated"
        ws1.send_text(
            json.dumps(
                {"type": "start", "meeting_id": meeting_id, "consent_notice_version": "2026-01"}
            )
        )
        assert ws1.receive_json()["state"] == "recording"

        ws2.send_text(json.dumps({"type": "auth", "token": token}))
        assert ws2.receive_json()["state"] == "authenticated"
        ws2.send_text(
            json.dumps({"type": "start", "meeting_id": m2, "consent_notice_version": "2026-01"})
        )
        assert ws2.receive_json()["code"] == "CONCURRENCY_LIMIT"
