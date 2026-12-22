import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Literal

import sqlalchemy as sa
from fastapi import status
from redis.asyncio import Redis
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models.quota import OrgQuota, OrgUsage
from app.errors import AppError

QuotaMetric = Literal["meeting_minutes", "storage_bytes", "requests"]

DIRTY_SET_KEY = "usage:dirty"

_DRAIN_HASH_SCRIPT = """
local hash_key = KEYS[1]
local dirty_key = KEYS[2]
local member = ARGV[1]
local entries = redis.call('HGETALL', hash_key)
if #entries > 0 then
  redis.call('DEL', hash_key)
end
redis.call('SREM', dirty_key, member)
return entries
"""


@dataclass(frozen=True, slots=True)
class UsageSnapshot:
    org_id: uuid.UUID
    period_date: date
    meeting_minutes_used: int
    meeting_minutes_limit: int
    storage_bytes_used: int
    storage_bytes_limit: int
    requests_used_today: int
    requests_limit: int
    pending_redis_meeting_minutes: int
    pending_redis_storage_bytes: int
    pending_redis_requests: int


def utc_today() -> date:
    return datetime.now(UTC).date()


def usage_hash_key(org_id: uuid.UUID, period_date: date) -> str:
    return f"usage:{org_id}:{period_date.isoformat()}"


def usage_dirty_member(org_id: uuid.UUID, period_date: date) -> str:
    return f"{org_id}:{period_date.isoformat()}"


class QuotaService:
    def __init__(self, session: AsyncSession, redis: Redis, settings: Settings) -> None:
        self._session = session
        self._redis = redis
        self._settings = settings

    async def ensure_default_quota(self, org_id: uuid.UUID) -> OrgQuota:
        stmt = sa.select(OrgQuota).where(OrgQuota.org_id == org_id)
        quota = (await self._session.execute(stmt)).scalar_one_or_none()
        if quota is not None:
            return quota
        quota = OrgQuota(
            org_id=org_id,
            max_meeting_minutes=self._settings.default_org_max_meeting_minutes,
            max_storage_bytes=self._settings.default_org_max_storage_bytes,
            max_requests=self._settings.default_org_max_requests,
        )
        self._session.add(quota)
        await self._session.flush()
        return quota

    async def get_quota(self, org_id: uuid.UUID) -> OrgQuota:
        return await self.ensure_default_quota(org_id)

    async def update_quota(
        self,
        org_id: uuid.UUID,
        *,
        max_meeting_minutes: int | None = None,
        max_storage_bytes: int | None = None,
        max_requests: int | None = None,
    ) -> OrgQuota:
        quota = await self.ensure_default_quota(org_id)
        if max_meeting_minutes is not None:
            quota.max_meeting_minutes = max_meeting_minutes
        if max_storage_bytes is not None:
            quota.max_storage_bytes = max_storage_bytes
        if max_requests is not None:
            quota.max_requests = max_requests
        await self._session.flush()
        return quota

    async def _read_pending(self, org_id: uuid.UUID, period_date: date) -> dict[str, int]:
        raw: dict[str, str] = await self._redis.hgetall(usage_hash_key(org_id, period_date))  # type: ignore[misc]
        return {
            "meeting_minutes": int(raw.get("meeting_minutes", 0)),
            "storage_bytes": int(raw.get("storage_bytes", 0)),
            "requests": int(raw.get("requests", 0)),
        }

    async def get_usage_snapshot(
        self,
        org_id: uuid.UUID,
        period_date: date | None = None,
    ) -> UsageSnapshot:
        target_date = period_date or utc_today()
        quota = await self.ensure_default_quota(org_id)

        totals_stmt = sa.select(
            sa.func.coalesce(sa.func.sum(OrgUsage.meeting_minutes_used), 0),
            sa.func.coalesce(sa.func.sum(OrgUsage.storage_bytes_used), 0),
        ).where(OrgUsage.org_id == org_id)
        total_minutes, total_storage = (await self._session.execute(totals_stmt)).one()

        today_stmt = sa.select(
            sa.func.coalesce(OrgUsage.requests_used, 0),
        ).where(OrgUsage.org_id == org_id, OrgUsage.period_date == target_date)
        today_requests = (await self._session.execute(today_stmt)).scalar_one_or_none() or 0

        pending = await self._read_pending(org_id, target_date)
        return UsageSnapshot(
            org_id=org_id,
            period_date=target_date,
            meeting_minutes_used=int(total_minutes) + pending["meeting_minutes"],
            meeting_minutes_limit=quota.max_meeting_minutes,
            storage_bytes_used=int(total_storage) + pending["storage_bytes"],
            storage_bytes_limit=quota.max_storage_bytes,
            requests_used_today=int(today_requests) + pending["requests"],
            requests_limit=quota.max_requests,
            pending_redis_meeting_minutes=pending["meeting_minutes"],
            pending_redis_storage_bytes=pending["storage_bytes"],
            pending_redis_requests=pending["requests"],
        )

    async def check_and_consume(
        self,
        org_id: uuid.UUID,
        *,
        requests: int = 0,
        meeting_minutes: int = 0,
        storage_bytes: int = 0,
        period_date: date | None = None,
    ) -> None:
        target_date = period_date or utc_today()
        snapshot = await self.get_usage_snapshot(org_id, target_date)

        checks: list[tuple[QuotaMetric, int, int, int]] = [
            ("requests", requests, snapshot.requests_used_today, snapshot.requests_limit),
            (
                "meeting_minutes",
                meeting_minutes,
                snapshot.meeting_minutes_used,
                snapshot.meeting_minutes_limit,
            ),
            (
                "storage_bytes",
                storage_bytes,
                snapshot.storage_bytes_used,
                snapshot.storage_bytes_limit,
            ),
        ]
        for metric, delta, used, limit in checks:
            if delta > 0 and used + delta > limit:
                raise AppError(
                    code="QUOTA_EXCEEDED",
                    message=f"Organization quota exceeded for {metric}",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    details={
                        "metric": metric,
                        "used": used,
                        "requested": delta,
                        "limit": limit,
                    },
                )

        if requests == 0 and meeting_minutes == 0 and storage_bytes == 0:
            return

        key = usage_hash_key(org_id, target_date)
        member = usage_dirty_member(org_id, target_date)
        async with self._redis.pipeline(transaction=True) as pipe:
            if requests > 0:
                pipe.hincrby(key, "requests", requests)
            if meeting_minutes > 0:
                pipe.hincrby(key, "meeting_minutes", meeting_minutes)
            if storage_bytes > 0:
                pipe.hincrby(key, "storage_bytes", storage_bytes)
            pipe.sadd(DIRTY_SET_KEY, member)
            await pipe.execute()

    async def flush_bucket(self, org_id: uuid.UUID, period_date: date) -> bool:
        key = usage_hash_key(org_id, period_date)
        member = usage_dirty_member(org_id, period_date)
        raw_entries: list[str] = await self._redis.eval(  # type: ignore[no-untyped-call]
            _DRAIN_HASH_SCRIPT,
            2,
            key,
            DIRTY_SET_KEY,
            member,
        )
        if not raw_entries:
            return False

        deltas: dict[str, int] = {}
        for idx in range(0, len(raw_entries), 2):
            deltas[str(raw_entries[idx])] = int(raw_entries[idx + 1])

        minutes = deltas.get("meeting_minutes", 0)
        storage = deltas.get("storage_bytes", 0)
        requests = deltas.get("requests", 0)
        if minutes == 0 and storage == 0 and requests == 0:
            return False

        stmt = pg_insert(OrgUsage).values(
            org_id=org_id,
            period_date=period_date,
            meeting_minutes_used=minutes,
            storage_bytes_used=storage,
            requests_used=requests,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[OrgUsage.org_id, OrgUsage.period_date],
            set_={
                "meeting_minutes_used": OrgUsage.meeting_minutes_used + stmt.excluded.meeting_minutes_used,
                "storage_bytes_used": OrgUsage.storage_bytes_used + stmt.excluded.storage_bytes_used,
                "requests_used": OrgUsage.requests_used + stmt.excluded.requests_used,
                "updated_at": sa.func.now(),
            },
        )
        await self._session.execute(stmt)
        await self._session.flush()
        return True

    async def flush_org(self, org_id: uuid.UUID) -> int:
        members: set[str] = await self._redis.smembers(DIRTY_SET_KEY)  # type: ignore[misc]
        prefix = f"{org_id}:"
        flushed = 0
        for member in members:
            if not member.startswith(prefix):
                continue
            date_part = member[len(prefix) :]
            if await self.flush_bucket(org_id, date.fromisoformat(date_part)):
                flushed += 1
        return flushed

    async def flush_all_dirty(self) -> int:
        members: set[str] = await self._redis.smembers(DIRTY_SET_KEY)  # type: ignore[misc]
        flushed = 0
        for member in members:
            org_str, date_str = member.split(":", 1)
            if await self.flush_bucket(uuid.UUID(org_str), date.fromisoformat(date_str)):
                flushed += 1
        return flushed
