import base64
import io
import os
import struct
import wave
from collections.abc import AsyncIterator

import pytest
import sqlalchemy as sa
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings
from app.cache.redis import get_redis
from app.config import Settings, get_settings
from app.db.models.consent import ConsentRecord
from app.db.session import get_db_session
from app.email.console import ConsoleEmailSender
from app.email.factory import build_email_sender
from app.email.fake import FakeEmailSender
from app.email.smtp import SMTPEmailSender
from app.main import create_app
from app.security.encryption import EnvKeyProvider, build_key_provider
from tests.conftest import auth_headers, register_user


def _make_wav() -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(struct.pack("<h", 0) * 16000)
    return buf.getvalue()


def test_env_key_provider_roundtrip_and_rotation() -> None:
    key_v1 = os.urandom(32)
    key_v2 = os.urandom(32)
    provider_v1 = EnvKeyProvider(keys={"v1": key_v1}, active_key_id="v1")
    blob = provider_v1.encrypt("alice@example.com")
    assert blob.key_id == "v1"
    assert "alice@example.com" not in blob.ciphertext
    assert provider_v1.decrypt(blob) == "alice@example.com"

    provider_v2 = EnvKeyProvider(keys={"v1": key_v1, "v2": key_v2}, active_key_id="v2")
    assert provider_v2.decrypt(blob) == "alice@example.com"
    new_blob = provider_v2.encrypt("bob@example.com")
    assert new_blob.key_id == "v2"
    assert provider_v2.decrypt(new_blob) == "bob@example.com"

    with pytest.raises(KeyError):
        provider_v1.decrypt(new_blob)


def test_build_key_provider_requires_keys_in_prod() -> None:
    settings = Settings(
        environment="production",
        pii_encryption_keys="",
        jwt_secret_key="prod-secret-key-at-least-thirty-two-chars",
    )
    with pytest.raises(RuntimeError):
        build_key_provider(settings)

    key_b64 = base64.b64encode(os.urandom(32)).decode("ascii")
    prod_ok = Settings(
        environment="production",
        pii_encryption_keys=f"k1:{key_b64}",
        pii_active_key_id="k1",
        jwt_secret_key="prod-secret-key-at-least-thirty-two-chars",
    )
    kp = build_key_provider(prod_ok)
    assert kp.active_key_id == "k1"
    assert kp.decrypt(kp.encrypt("secret-ssn")) == "secret-ssn"


async def test_email_sender_factory_and_adapters() -> None:
    assert isinstance(build_email_sender(Settings(email_backend="console")), ConsoleEmailSender)
    assert isinstance(build_email_sender(Settings(email_backend="smtp")), SMTPEmailSender)
    fake = build_email_sender(Settings(email_backend="fake"))
    assert isinstance(fake, FakeEmailSender)
    await fake.send_invitation(
        to_email="u@example.com",
        org_name="Org",
        role="member",
        invite_token="tok-123",
    )
    assert len(fake.sent) == 1
    await ConsoleEmailSender().send_invitation(
        to_email="u@example.com",
        org_name="Org",
        role="member",
        invite_token="tok-123",
    )


async def test_invite_token_hidden_in_local_env(
    db_session: AsyncSession,
    redis_client: Redis,
) -> None:
    local_settings = Settings(
        environment="local",
        email_backend="fake",
        jwt_secret_key="local-test-secret-key-at-least-thirty-two-bytes",
    )
    app = create_app(local_settings)

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    async def override_redis() -> AsyncIterator[Redis]:
        yield redis_client

    def override_settings() -> Settings:
        return local_settings

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_settings] = override_settings
    app.dependency_overrides[get_app_settings] = override_settings

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as local_client:
        owner = await register_user(local_client, "localowner@example.com", "Local Owner")
        org_id = (
            await local_client.post(
                "/api/v1/orgs",
                headers=auth_headers(owner),
                json={"name": "Local Org", "slug": "local-org"},
            )
        ).json()["id"]
        invite = await local_client.post(
            f"/api/v1/orgs/{org_id}/invitations",
            headers=auth_headers(owner),
            json={"email": "invitee@example.com", "role": "member"},
        )
        assert invite.status_code == 201
        assert invite.json()["invite_token"] is None


async def test_upload_enforces_consent_record(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    owner = await register_user(client, "consentowner@example.com", "Consent Owner")
    org_id = (
        await client.post(
            "/api/v1/orgs",
            headers=auth_headers(owner),
            json={"name": "Consent Org", "slug": "consent-org"},
        )
    ).json()["id"]
    meeting_id = (
        await client.post(
            f"/api/v1/orgs/{org_id}/meetings",
            headers=auth_headers(owner),
            json={"title": "No Consent Meeting", "consent_recorded": False},
        )
    ).json()["id"]

    blocked = await client.post(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/upload?sync=true",
        headers=auth_headers(owner),
        files={"file": ("a.wav", _make_wav(), "audio/wav")},
    )
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "CONSENT_REQUIRED"

    consent = await client.post(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/consent",
        headers=auth_headers(owner),
        json={"notice_version": "2026-01", "source": "upload"},
    )
    assert consent.status_code == 201
    assert consent.json()["notice_version"] == "2026-01"

    rows = (
        (
            await db_session.execute(
                sa.select(ConsentRecord).where(ConsentRecord.meeting_id == meeting_id)
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 1

    allowed = await client.post(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/upload?sync=true",
        headers=auth_headers(owner),
        files={"file": ("a.wav", _make_wav(), "audio/wav")},
    )
    assert allowed.status_code == 202
