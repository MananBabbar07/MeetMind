import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import sqlalchemy as sa
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.pipeline import get_storage
from app.db.models.audit import AuditLog
from app.db.models.meeting import Meeting, MeetingStatus
from app.db.models.pipeline import Embedding, PIIMapping, TranscriptSegment
from app.db.models.policy import OrgPolicy
from app.db.models.qa import QADelivery, QAMessage, QAMessageMeeting, QAQuestionSource, QASession
from app.services.retention import purge_expired_audio
from app.storage.local import LocalStorage
from tests.conftest import auth_headers, register_user


async def test_audio_and_transcript_retention_purge_job(
    client: AsyncClient,
    db_session: AsyncSession,
    tmp_path: Path,
) -> None:
    storage = LocalStorage(str(tmp_path))
    owner = await register_user(client, "ret@example.com", "Ret Owner")
    org_id = uuid.UUID(
        (
            await client.post(
                "/api/v1/orgs",
                headers=auth_headers(owner),
                json={"name": "Ret Org", "slug": "ret-org"},
            )
        ).json()["id"]
    )
    policy = (
        await db_session.execute(sa.select(OrgPolicy).where(OrgPolicy.org_id == org_id))
    ).scalar_one()
    policy.audio_retention_days = 0
    policy.transcript_retention_days = 10
    await db_session.commit()

    meeting_id = uuid.UUID(
        (
            await client.post(
                f"/api/v1/orgs/{org_id}/meetings",
                headers=auth_headers(owner),
                json={"title": "Expired Meeting", "consent_recorded": True},
            )
        ).json()["id"]
    )
    orig_key = f"meetings/{org_id}/{meeting_id}/original.wav"
    norm_key = f"meetings/{org_id}/{meeting_id}/normalized.wav"
    await storage.put_bytes(orig_key, b"orig", "audio/wav")
    await storage.put_bytes(norm_key, b"norm", "audio/wav")

    meeting = await db_session.get(Meeting, meeting_id)
    assert meeting is not None
    meeting.audio_storage_key = orig_key
    meeting.normalized_audio_storage_key = norm_key
    meeting.status = MeetingStatus.FINALIZED
    meeting.finalized_at = datetime.now(UTC) - timedelta(days=15)
    await db_session.commit()

    counts = await purge_expired_audio(db_session, storage)
    await db_session.commit()
    assert counts["audio_purged"] == 1
    assert counts["transcripts_purged"] == 1
    assert await storage.exists(orig_key) is False
    assert await storage.exists(norm_key) is False

    refreshed = await db_session.get(Meeting, meeting_id)
    assert refreshed is not None
    assert refreshed.audio_purged is True
    assert refreshed.transcript_purged is True
    assert refreshed.audio_storage_key is None


async def test_hard_delete_meeting_cascades_and_keeps_audit(
    client: AsyncClient,
    db_session: AsyncSession,
    tmp_path: Path,
) -> None:
    storage = LocalStorage(str(tmp_path))
    transport = client._transport
    assert hasattr(transport, "app")
    transport.app.dependency_overrides[get_storage] = lambda: storage

    owner = await register_user(client, "delowner@example.com", "Del Owner")
    member = await register_user(client, "delmember@example.com", "Del Member")
    org_id_str = (
        await client.post(
            "/api/v1/orgs",
            headers=auth_headers(owner),
            json={"name": "Del Org", "slug": "del-org"},
        )
    ).json()["id"]
    org_id = uuid.UUID(org_id_str)

    inv = await client.post(
        f"/api/v1/orgs/{org_id_str}/invitations",
        headers=auth_headers(owner),
        json={"email": "delmember@example.com", "role": "member"},
    )
    await client.post(
        "/api/v1/orgs/invitations/accept",
        headers=auth_headers(member),
        json={"token": inv.json()["invite_token"]},
    )

    meeting_id_str = (
        await client.post(
            f"/api/v1/orgs/{org_id_str}/meetings",
            headers=auth_headers(member),
            json={"title": "Secret Meeting", "consent_recorded": True},
        )
    ).json()["id"]
    meeting_id = uuid.UUID(meeting_id_str)

    orig_key = f"meetings/{org_id}/{meeting_id}/original.wav"
    norm_key = f"meetings/{org_id}/{meeting_id}/normalized.wav"
    await storage.put_bytes(orig_key, b"orig", "audio/wav")
    await storage.put_bytes(norm_key, b"norm", "audio/wav")

    meeting = await db_session.get(Meeting, meeting_id)
    assert meeting is not None
    meeting.audio_storage_key = orig_key
    meeting.normalized_audio_storage_key = norm_key

    from app.config import get_settings
    from app.security.encryption import build_key_provider

    blob = build_key_provider(get_settings()).encrypt("secret@example.com")
    owner_id = uuid.UUID(str(owner["user"]["id"]))
    db_session.add(
        PIIMapping(
            org_id=org_id,
            meeting_id=meeting_id,
            placeholder="<EMAIL_ADDRESS_1>",
            entity_type="EMAIL_ADDRESS",
            ciphertext=blob.ciphertext,
            nonce=blob.nonce,
            wrapped_dek=blob.wrapped_dek,
            key_id=blob.key_id,
        )
    )
    db_session.add(
        Embedding(
            org_id=org_id,
            meeting_id=meeting_id,
            source_type="transcript_chunk",
            source_id=meeting_id,
            content="Secret roadmap launch details",
            start_ms=0,
            end_ms=2000,
            embedding=[0.01] * 384,
            model_name="hash-ngram-384-v1",
        )
    )
    qa_session = QASession(org_id=org_id, user_id=owner_id, title="Ask secret")
    db_session.add(qa_session)
    await db_session.flush()
    qa_msg = QAMessage(
        session_id=qa_session.id,
        org_id=org_id,
        user_id=owner_id,
        question="What was secret?",
        question_source=QAQuestionSource.TEXT,
        answer="Secret roadmap launch details",
        delivery=QADelivery.TEXT,
    )
    db_session.add(qa_msg)
    await db_session.flush()
    db_session.add(QAMessageMeeting(qa_message_id=qa_msg.id, meeting_id=meeting_id))
    await db_session.commit()

    member_del = await client.delete(
        f"/api/v1/orgs/{org_id_str}/meetings/{meeting_id_str}",
        headers=auth_headers(member),
    )
    assert member_del.status_code == 403

    owner_del = await client.delete(
        f"/api/v1/orgs/{org_id_str}/meetings/{meeting_id_str}",
        headers=auth_headers(owner),
    )
    assert owner_del.status_code == 204

    assert await storage.exists(orig_key) is False
    assert await storage.exists(norm_key) is False
    assert await db_session.get(Meeting, meeting_id) is None
    assert await db_session.get(QAMessage, qa_msg.id) is None

    seg_count = (
        await db_session.execute(
            sa.select(sa.func.count())
            .select_from(TranscriptSegment)
            .where(TranscriptSegment.meeting_id == meeting_id)
        )
    ).scalar_one()
    emb_count = (
        await db_session.execute(
            sa.select(sa.func.count())
            .select_from(Embedding)
            .where(Embedding.meeting_id == meeting_id)
        )
    ).scalar_one()
    pii_count = (
        await db_session.execute(
            sa.select(sa.func.count())
            .select_from(PIIMapping)
            .where(PIIMapping.meeting_id == meeting_id)
        )
    ).scalar_one()
    assert (seg_count, emb_count, pii_count) == (0, 0, 0)

    audit_row = (
        await db_session.execute(
            sa.select(AuditLog).where(
                AuditLog.org_id == org_id,
                AuditLog.action == "meeting.deleted",
                AuditLog.resource_id == str(meeting_id),
            )
        )
    ).scalar_one()
    assert "Secret" not in str(audit_row.details)
