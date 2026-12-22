import pytest
import sqlalchemy as sa
from httpx import AsyncClient
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import auth_headers, register_user


async def test_audit_log_records_events_and_is_append_only(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    owner = await register_user(client, "auditor@meet.test", "Auditor")
    org_id = (
        await client.post(
            "/api/v1/orgs",
            headers=auth_headers(owner),
            json={"name": "Audit Org", "slug": "audit-org"},
        )
    ).json()["id"]

    meeting = await client.post(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=auth_headers(owner),
        json={"title": "Security Review"},
    )
    meeting_id = meeting.json()["id"]

    await client.get(
        f"/api/v1/orgs/{org_id}/meetings/{meeting_id}",
        headers=auth_headers(owner),
    )

    logs = await client.get(
        f"/api/v1/orgs/{org_id}/audit-logs",
        headers=auth_headers(owner),
    )
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()["items"]}
    assert "org.created" in actions
    assert "meeting.created" in actions
    assert "meeting.accessed" in actions

    filtered = await client.get(
        f"/api/v1/orgs/{org_id}/audit-logs?action=meeting.accessed",
        headers=auth_headers(owner),
    )
    assert filtered.status_code == 200
    assert filtered.json()["page"]["total"] == 1

    with pytest.raises(DBAPIError, match="append-only"):
        await db_session.execute(
            sa.text("UPDATE audit_log SET action = 'tampered' WHERE action = 'meeting.accessed'")
        )
    await db_session.rollback()

    with pytest.raises(DBAPIError, match="append-only"):
        await db_session.execute(
            sa.text("DELETE FROM audit_log WHERE action = 'meeting.accessed'")
        )
    await db_session.rollback()
