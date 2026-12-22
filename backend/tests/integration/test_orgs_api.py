from httpx import AsyncClient

from tests.conftest import auth_headers, register_user


async def test_org_lifecycle_invitations_roles_and_last_owner_protection(
    client: AsyncClient,
) -> None:
    owner = await register_user(client, "owner@acme.example.com", "Owner")
    admin = await register_user(client, "admin@acme.example.com", "Admin")
    member = await register_user(client, "member@acme.example.com", "Member")
    outsider = await register_user(client, "outsider@acme.example.com", "Outsider")

    org_resp = await client.post(
        "/api/v1/orgs",
        headers=auth_headers(owner),
        json={"name": "Acme Inc", "slug": "acme-inc"},
    )
    assert org_resp.status_code == 201
    org_id = org_resp.json()["id"]

    dup_slug = await client.post(
        "/api/v1/orgs",
        headers=auth_headers(owner),
        json={"name": "Acme Two", "slug": "acme-inc"},
    )
    assert dup_slug.status_code == 409

    denied_outsider = await client.get(f"/api/v1/orgs/{org_id}", headers=auth_headers(outsider))
    assert denied_outsider.status_code == 403

    invite_admin = await client.post(
        f"/api/v1/orgs/{org_id}/invitations",
        headers=auth_headers(owner),
        json={"email": "admin@acme.example.com", "role": "admin"},
    )
    assert invite_admin.status_code == 201
    admin_token = invite_admin.json()["invite_token"]

    mismatch = await client.post(
        "/api/v1/orgs/invitations/accept",
        headers=auth_headers(outsider),
        json={"token": admin_token},
    )
    assert mismatch.status_code == 403

    accept_admin = await client.post(
        "/api/v1/orgs/invitations/accept",
        headers=auth_headers(admin),
        json={"token": admin_token},
    )
    assert accept_admin.status_code == 201

    reuse_invite = await client.post(
        "/api/v1/orgs/invitations/accept",
        headers=auth_headers(admin),
        json={"token": admin_token},
    )
    assert reuse_invite.status_code == 409

    admin_invite_owner = await client.post(
        f"/api/v1/orgs/{org_id}/invitations",
        headers=auth_headers(admin),
        json={"email": "member@acme.example.com", "role": "owner"},
    )
    assert admin_invite_owner.status_code == 403

    admin_invite_member = await client.post(
        f"/api/v1/orgs/{org_id}/invitations",
        headers=auth_headers(admin),
        json={"email": "member@acme.example.com", "role": "member"},
    )
    assert admin_invite_member.status_code == 201
    accept_member = await client.post(
        "/api/v1/orgs/invitations/accept",
        headers=auth_headers(member),
        json={"token": admin_invite_member.json()["invite_token"]},
    )
    assert accept_member.status_code == 201

    owner_user = owner["user"]
    member_user = member["user"]
    assert isinstance(owner_user, dict)
    assert isinstance(member_user, dict)
    owner_id = str(owner_user["id"])
    member_id = str(member_user["id"])

    demote_last = await client.patch(
        f"/api/v1/orgs/{org_id}/members/{owner_id}",
        headers=auth_headers(owner),
        json={"role": "admin"},
    )
    assert demote_last.status_code == 409
    assert demote_last.json()["error"]["code"] == "LAST_OWNER_PROTECTED"

    remove_last = await client.delete(
        f"/api/v1/orgs/{org_id}/members/{owner_id}",
        headers=auth_headers(owner),
    )
    assert remove_last.status_code == 409

    admin_update_org = await client.patch(
        f"/api/v1/orgs/{org_id}",
        headers=auth_headers(admin),
        json={"name": "Blocked"},
    )
    assert admin_update_org.status_code == 403

    admin_demote_member = await client.patch(
        f"/api/v1/orgs/{org_id}/members/{member_id}",
        headers=auth_headers(admin),
        json={"role": "guest"},
    )
    assert admin_demote_member.status_code == 200
    assert admin_demote_member.json()["role"] == "guest"

    owner_update_policy = await client.patch(
        f"/api/v1/orgs/{org_id}/policy",
        headers=auth_headers(admin),
        json={"live_confidence_threshold": 0.85},
    )
    assert owner_update_policy.status_code == 200
    assert owner_update_policy.json()["live_confidence_threshold"] == 0.85

    remove_member = await client.delete(
        f"/api/v1/orgs/{org_id}/members/{member_id}",
        headers=auth_headers(admin),
    )
    assert remove_member.status_code == 204


async def test_invite_token_hidden_outside_local_env(
    db_session: object,
    redis_client: object,
) -> None:
    from collections.abc import AsyncIterator

    from httpx import ASGITransport, AsyncClient
    from redis.asyncio import Redis
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.api.deps import get_app_settings
    from app.cache.redis import get_redis
    from app.config import Settings, get_settings
    from app.db.session import get_db_session
    from app.main import create_app

    prod_settings = Settings(
        environment="production",
        jwt_secret_key="prod-test-secret-key-at-least-thirty-two-bytes",
    )
    app = create_app(prod_settings)

    async def override_db() -> AsyncIterator[AsyncSession]:
        assert isinstance(db_session, AsyncSession)
        yield db_session

    async def override_redis() -> AsyncIterator[Redis]:
        assert isinstance(redis_client, Redis)
        yield redis_client

    def override_settings() -> Settings:
        return prod_settings

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_settings] = override_settings
    app.dependency_overrides[get_app_settings] = override_settings

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as prod_client:
        owner = await register_user(prod_client, "prodowner@example.com", "Prod Owner")
        org_id = (
            await prod_client.post(
                "/api/v1/orgs",
                headers=auth_headers(owner),
                json={"name": "Prod Org", "slug": "prod-org"},
            )
        ).json()["id"]
        invite = await prod_client.post(
            f"/api/v1/orgs/{org_id}/invitations",
            headers=auth_headers(owner),
            json={"email": "newbie@example.com", "role": "member"},
        )
        assert invite.status_code == 201
        assert invite.json()["invite_token"] is None
