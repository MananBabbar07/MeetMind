from httpx import AsyncClient

from tests.conftest import auth_headers, register_user


async def _invite_and_accept(
    client: AsyncClient,
    org_id: str,
    inviter_headers: dict[str, str],
    user_auth: dict[str, object],
    role: str,
) -> str:
    user = user_auth["user"]
    assert isinstance(user, dict)
    invite = await client.post(
        f"/api/v1/orgs/{org_id}/invitations",
        headers=inviter_headers,
        json={"email": user["email"], "role": role},
    )
    assert invite.status_code == 201
    accept = await client.post(
        "/api/v1/orgs/invitations/accept",
        headers=auth_headers(user_auth),
        json={"token": invite.json()["invite_token"]},
    )
    assert accept.status_code == 201
    return str(user["id"])


async def test_meeting_permissions_layered_on_org_roles(client: AsyncClient) -> None:
    owner = await register_user(client, "o@meet.example.com", "Owner")
    admin = await register_user(client, "a@meet.example.com", "Admin")
    creator = await register_user(client, "c@meet.example.com", "Creator")
    peer = await register_user(client, "p@meet.example.com", "Peer")
    guest = await register_user(client, "g@meet.example.com", "Guest")

    org_id = (
        await client.post(
            "/api/v1/orgs",
            headers=auth_headers(owner),
            json={"name": "Meet Org", "slug": "meet-org"},
        )
    ).json()["id"]

    await _invite_and_accept(client, org_id, auth_headers(owner), admin, "admin")
    creator_id = await _invite_and_accept(client, org_id, auth_headers(owner), creator, "member")
    peer_id = await _invite_and_accept(client, org_id, auth_headers(owner), peer, "member")
    guest_id = await _invite_and_accept(client, org_id, auth_headers(owner), guest, "guest")

    guest_create = await client.post(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=auth_headers(guest),
        json={"title": "Nope"},
    )
    assert guest_create.status_code == 403

    created = await client.post(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=auth_headers(creator),
        json={"title": "Sprint Planning", "duration_seconds": 1800, "consent_recorded": True},
    )
    assert created.status_code == 201
    meeting_id = created.json()["id"]

    peer_view_denied = await client.get(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}",
        headers=auth_headers(peer),
    )
    assert peer_view_denied.status_code == 403

    admin_view_ok = await client.get(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}",
        headers=auth_headers(admin),
    )
    assert admin_view_ok.status_code == 200

    guest_owner_denied = await client.post(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions",
        headers=auth_headers(creator),
        json={"user_id": guest_id, "role": "owner"},
    )
    assert guest_owner_denied.status_code == 403

    grant_peer_editor = await client.post(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions",
        headers=auth_headers(creator),
        json={"user_id": peer_id, "role": "editor"},
    )
    assert grant_peer_editor.status_code == 200

    grant_guest_viewer = await client.post(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions",
        headers=auth_headers(creator),
        json={"user_id": guest_id, "role": "viewer"},
    )
    assert grant_guest_viewer.status_code == 200

    guest_edit_denied = await client.patch(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}",
        headers=auth_headers(guest),
        json={"title": "Hacked"},
    )
    assert guest_edit_denied.status_code == 403

    peer_edit_ok = await client.patch(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}",
        headers=auth_headers(peer),
        json={"title": "Sprint Planning Updated"},
    )
    assert peer_edit_ok.status_code == 200

    peer_delete_denied = await client.delete(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}",
        headers=auth_headers(peer),
    )
    assert peer_delete_denied.status_code == 403

    revoke_last_owner = await client.delete(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions/{creator_id}",
        headers=auth_headers(creator),
    )
    assert revoke_last_owner.status_code == 409

    revoke_guest = await client.delete(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/permissions/{guest_id}",
        headers=auth_headers(creator),
    )
    assert revoke_guest.status_code == 204

    guest_list = await client.get(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=auth_headers(guest),
    )
    assert guest_list.status_code == 200
    assert guest_list.json() == []

    creator_delete_denied = await client.delete(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}",
        headers=auth_headers(creator),
    )
    assert creator_delete_denied.status_code == 403

    owner_delete = await client.delete(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}",
        headers=auth_headers(owner),
    )
    assert owner_delete.status_code == 204
