import sqlalchemy as sa
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.audit import AuditLog
from tests.conftest import auth_headers, register_user


async def test_register_login_me_and_duplicate_email(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    created = await register_user(client, "Alice@Example.com", "Alice Smith", "SuperSecret123!")
    user = created["user"]
    assert isinstance(user, dict)
    assert user["email"] == "alice@example.com"

    dup = await client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "full_name": "Dup", "password": "SuperSecret123!"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["code"] == "INVALID_CREDENTIALS"

    failed_audit = (
        await db_session.execute(
            sa.select(AuditLog).where(AuditLog.action == "auth.login.failed")
        )
    ).scalar_one_or_none()
    assert failed_audit is not None

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "SuperSecret123!"},
    )
    assert login.status_code == 200
    me = await client.get("/api/v1/auth/me", headers=auth_headers(login.json()))
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "alice@example.com"


async def test_refresh_rotation_reuse_detection_and_logout(client: AsyncClient) -> None:
    auth = await register_user(client, "bob@example.com", "Bob Jones")
    tokens = auth["tokens"]
    assert isinstance(tokens, dict)
    refresh_1 = str(tokens["refresh_token"])

    rotated = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rotated.status_code == 200
    refresh_2 = rotated.json()["refresh_token"]
    assert refresh_2 != refresh_1

    reused = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

    after_reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert after_reuse.status_code == 401

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    headers = auth_headers(login.json())
    refresh_3 = login.json()["tokens"]["refresh_token"]

    logout = await client.post(
        "/api/v1/auth/logout",
        headers=headers,
        json={"refresh_token": refresh_3},
    )
    assert logout.status_code == 200

    me_after = await client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401
    assert me_after.json()["error"]["code"] == "TOKEN_REVOKED"

    refresh_after = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_3})
    assert refresh_after.status_code == 401


async def test_missing_or_invalid_bearer_rejected(client: AsyncClient) -> None:
    missing = await client.get("/api/v1/auth/me")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"

    invalid = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer bad.token"})
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "INVALID_TOKEN"
