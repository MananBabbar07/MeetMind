import uuid

import sqlalchemy as sa
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models.quota import OrgUsage
from app.services.quotas import QuotaService
from tests.conftest import auth_headers, register_user


async def test_quota_tracking_flush_and_enforcement(
    client: AsyncClient,
    db_session: AsyncSession,
    redis_client: Redis,
    test_settings: Settings,
) -> None:
    owner = await register_user(client, "quota@meet.example.com", "Quota Owner")
    org_id = (
        await client.post(
            "/api/v1/orgs",
            headers=auth_headers(owner),
            json={"name": "Quota Org", "slug": "quota-org"},
        )
    ).json()["id"]

    update_quota = await client.patch(
        f"/api/v1/orgs/{org_id}/quota",
        headers=auth_headers(owner),
        json={"max_meeting_minutes": 10, "max_storage_bytes": 1000, "max_requests": 3},
    )
    assert update_quota.status_code == 200

    first_meeting = await client.post(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=auth_headers(owner),
        json={"title": "Short", "duration_seconds": 300, "audio_size_bytes": 500},
    )
    assert first_meeting.status_code == 201

    usage_before_flush = await client.get(
        f"/api/v1/orgs/{org_id}/usage",
        headers=auth_headers(owner),
    )
    assert usage_before_flush.status_code == 200
    body = usage_before_flush.json()
    assert body["meeting_minutes_used"] == 5
    assert body["storage_bytes_used"] == 500
    assert body["requests_used_today"] == 1
    assert body["pending_redis_requests"] == 1

    flush = await client.post(
        f"/api/v1/orgs/{org_id}/usage/flush",
        headers=auth_headers(owner),
    )
    assert flush.status_code == 200
    assert flush.json()["flushed_buckets"] == 1

    usage_after_flush = await client.get(
        f"/api/v1/orgs/{org_id}/usage",
        headers=auth_headers(owner),
    )
    assert usage_after_flush.json()["pending_redis_requests"] == 0
    assert usage_after_flush.json()["meeting_minutes_used"] == 5

    row = (
        await db_session.execute(sa.select(OrgUsage).where(OrgUsage.org_id == uuid.UUID(org_id)))
    ).scalar_one()
    assert row.meeting_minutes_used == 5
    assert row.storage_bytes_used == 500
    assert row.requests_used == 1

    over_minutes = await client.post(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=auth_headers(owner),
        json={"title": "Too Long", "duration_seconds": 600},
    )
    assert over_minutes.status_code == 429
    assert over_minutes.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert over_minutes.json()["error"]["details"]["metric"] == "meeting_minutes"

    service = QuotaService(db_session, redis_client, test_settings)
    await service.check_and_consume(uuid.UUID(org_id), requests=2)
    assert await service.flush_all_dirty() == 1
    await db_session.commit()

    over_requests = await client.post(
        f"/api/v1/orgs/{org_id}/meetings",
        headers=auth_headers(owner),
        json={"title": "Over Request Limit"},
    )
    assert over_requests.status_code == 429
    assert over_requests.json()["error"]["details"]["metric"] == "requests"


async def test_atomic_quota_reserve_under_concurrency(
    client: AsyncClient,
    db_session: AsyncSession,
    redis_client: Redis,
    test_settings: Settings,
) -> None:
    import asyncio

    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool

    from app.errors import AppError
    from tests.conftest import TEST_DATABASE_URL

    owner = await register_user(client, "conc@meet.example.com", "Conc Owner")
    org_id_str = (
        await client.post(
            "/api/v1/orgs",
            headers=auth_headers(owner),
            json={"name": "Conc Org", "slug": "conc-org"},
        )
    ).json()["id"]
    org_id = uuid.UUID(org_id_str)
    await client.patch(
        f"/api/v1/orgs/{org_id_str}/quota",
        headers=auth_headers(owner),
        json={"max_meeting_minutes": 100, "max_storage_bytes": 1_000_000, "max_requests": 5},
    )

    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def attempt() -> bool:
        async with factory() as s:
            svc = QuotaService(s, redis_client, test_settings)
            try:
                await svc.check_and_consume(org_id, requests=1)
                return True
            except AppError as exc:
                assert exc.status_code == 429
                return False

    results = await asyncio.gather(*(attempt() for _ in range(20)))
    await engine.dispose()
    assert sum(results) == 5
    snapshot = await QuotaService(db_session, redis_client, test_settings).get_usage_snapshot(
        org_id
    )
    assert snapshot.requests_used_today == 5
