import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

import sqlalchemy as sa
from fastapi import status
from redis.asyncio import Redis
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.cache.redis import redis_eval, redis_hgetall, redis_smembers
from app.config import Settings
from app.db.models.quota import OrgQuota, OrgUsage
from app.errors import AppError

DIRTY_SET_KEY = "usage:dirty"
BASE_TTL_SECONDS = 3600

_RESERVE_SCRIPT = """
local hash_key = KEYS[1]
local dirty_key = KEYS[2]
local base_min_key = KEYS[3]
local base_stor_key = KEYS[4]
local base_req_key = KEYS[5]
local base_voice_key = KEYS[6]

local member = ARGV[1]
local req_delta = tonumber(ARGV[2])
local min_delta = tonumber(ARGV[3])
local stor_delta = tonumber(ARGV[4])
local voice_delta = tonumber(ARGV[5])
local req_limit = tonumber(ARGV[6])
local min_limit = tonumber(ARGV[7])
local stor_limit = tonumber(ARGV[8])
local voice_limit = tonumber(ARGV[9])
local db_req = tonumber(ARGV[10])
local db_min = tonumber(ARGV[11])
local db_stor = tonumber(ARGV[12])
local db_voice = tonumber(ARGV[13])
local ttl = tonumber(ARGV[14])

if redis.call('EXISTS', base_min_key) == 0 then
  redis.call('SET', base_min_key, db_min, 'EX', ttl)
end
if redis.call('EXISTS', base_stor_key) == 0 then
  redis.call('SET', base_stor_key, db_stor, 'EX', ttl)
end
if redis.call('EXISTS', base_req_key) == 0 then
  redis.call('SET', base_req_key, db_req, 'EX', ttl)
end
if redis.call('EXISTS', base_voice_key) == 0 then
  redis.call('SET', base_voice_key, db_voice, 'EX', ttl)
end

local base_min = tonumber(redis.call('GET', base_min_key) or '0')
local base_stor = tonumber(redis.call('GET', base_stor_key) or '0')
local base_req = tonumber(redis.call('GET', base_req_key) or '0')
local base_voice = tonumber(redis.call('GET', base_voice_key) or '0')

local pend_min = tonumber(redis.call('HGET', hash_key, 'meeting_minutes') or '0')
local pend_stor = tonumber(redis.call('HGET', hash_key, 'storage_bytes') or '0')
local pend_req = tonumber(redis.call('HGET', hash_key, 'requests') or '0')
local pend_voice = tonumber(redis.call('HGET', hash_key, 'voice_seconds') or '0')

if req_delta > 0 and (base_req + pend_req + req_delta) > req_limit then
  return {'0', 'requests', tostring(base_req + pend_req), tostring(req_limit)}
end
if min_delta > 0 and (base_min + pend_min + min_delta) > min_limit then
  return {'0', 'meeting_minutes', tostring(base_min + pend_min), tostring(min_limit)}
end
if stor_delta > 0 and (base_stor + pend_stor + stor_delta) > stor_limit then
  return {'0', 'storage_bytes', tostring(base_stor + pend_stor), tostring(stor_limit)}
end
if voice_delta > 0 and (base_voice + pend_voice + voice_delta) > voice_limit then
  return {'0', 'voice_seconds', tostring(base_voice + pend_voice), tostring(voice_limit)}
end

local changed = false
if req_delta > 0 then
  redis.call('HINCRBY', hash_key, 'requests', req_delta)
  changed = true
end
if min_delta > 0 then
  redis.call('HINCRBY', hash_key, 'meeting_minutes', min_delta)
  changed = true
end
if stor_delta > 0 then
  redis.call('HINCRBY', hash_key, 'storage_bytes', stor_delta)
  changed = true
end
if voice_delta > 0 then
  redis.call('HINCRBY', hash_key, 'voice_seconds', voice_delta)
  changed = true
end
if changed then
  redis.call('SADD', dirty_key, member)
end

return {'1', '', '0', '0'}
"""

_DRAIN_HASH_SCRIPT = """
local hash_key = KEYS[1]
local dirty_key = KEYS[2]
local base_min_key = KEYS[3]
local base_stor_key = KEYS[4]
local base_req_key = KEYS[5]
local base_voice_key = KEYS[6]
local member = ARGV[1]

local entries = redis.call('HGETALL', hash_key)
if #entries > 0 then
  for i = 1, #entries, 2 do
    local field = entries[i]
    local val = tonumber(entries[i + 1])
    if field == 'meeting_minutes' and redis.call('EXISTS', base_min_key) == 1 then
      redis.call('INCRBY', base_min_key, val)
    elseif field == 'storage_bytes' and redis.call('EXISTS', base_stor_key) == 1 then
      redis.call('INCRBY', base_stor_key, val)
    elseif field == 'requests' and redis.call('EXISTS', base_req_key) == 1 then
      redis.call('INCRBY', base_req_key, val)
    elseif field == 'voice_seconds' and redis.call('EXISTS', base_voice_key) == 1 then
      redis.call('INCRBY', base_voice_key, val)
    end
  end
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
    voice_seconds_used: int
    voice_seconds_limit: int
    pending_redis_meeting_minutes: int
    pending_redis_storage_bytes: int
    pending_redis_requests: int
    pending_redis_voice_seconds: int


def utc_today() -> date:
    return datetime.now(UTC).date()


def usage_hash_key(org_id: uuid.UUID, period_date: date) -> str:
    return f"usage:{org_id}:{period_date.isoformat()}"


def usage_dirty_member(org_id: uuid.UUID, period_date: date) -> str:
    return f"{org_id}:{period_date.isoformat()}"


def base_minutes_key(org_id: uuid.UUID) -> str:
    return f"quota:base:{org_id}:meeting_minutes"


def base_storage_key(org_id: uuid.UUID) -> str:
    return f"quota:base:{org_id}:storage_bytes"


def base_requests_key(org_id: uuid.UUID, period_date: date) -> str:
    return f"quota:base:{org_id}:requests:{period_date.isoformat()}"


def base_voice_key(org_id: uuid.UUID) -> str:
    return f"quota:base:{org_id}:voice_seconds"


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
            max_voice_seconds=self._settings.default_org_max_voice_seconds,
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
        max_voice_seconds: int | None = None,
    ) -> OrgQuota:
        quota = await self.ensure_default_quota(org_id)
        if max_meeting_minutes is not None:
            quota.max_meeting_minutes = max_meeting_minutes
        if max_storage_bytes is not None:
            quota.max_storage_bytes = max_storage_bytes
        if max_requests is not None:
            quota.max_requests = max_requests
        if max_voice_seconds is not None:
            quota.max_voice_seconds = max_voice_seconds
        await self._session.flush()
        return quota

    async def _read_persisted_totals(
        self,
        org_id: uuid.UUID,
        target_date: date,
    ) -> tuple[int, int, int, int]:
        totals_stmt = sa.select(
            sa.func.coalesce(sa.func.sum(OrgUsage.meeting_minutes_used), 0),
            sa.func.coalesce(sa.func.sum(OrgUsage.storage_bytes_used), 0),
            sa.func.coalesce(sa.func.sum(OrgUsage.voice_seconds_used), 0),
        ).where(OrgUsage.org_id == org_id)
        total_minutes, total_storage, total_voice = (await self._session.execute(totals_stmt)).one()

        today_stmt = sa.select(sa.func.coalesce(OrgUsage.requests_used, 0)).where(
            OrgUsage.org_id == org_id,
            OrgUsage.period_date == target_date,
        )
        today_requests = (await self._session.execute(today_stmt)).scalar_one_or_none() or 0
        return int(total_minutes), int(total_storage), int(today_requests), int(total_voice)

    async def _read_pending(self, org_id: uuid.UUID, period_date: date) -> dict[str, int]:
        raw = await redis_hgetall(self._redis, usage_hash_key(org_id, period_date))
        return {
            "meeting_minutes": int(raw.get("meeting_minutes", 0)),
            "storage_bytes": int(raw.get("storage_bytes", 0)),
            "requests": int(raw.get("requests", 0)),
            "voice_seconds": int(raw.get("voice_seconds", 0)),
        }

    async def get_usage_snapshot(
        self,
        org_id: uuid.UUID,
        period_date: date | None = None,
    ) -> UsageSnapshot:
        target_date = period_date or utc_today()
        quota = await self.ensure_default_quota(org_id)
        (
            total_minutes,
            total_storage,
            today_requests,
            total_voice,
        ) = await self._read_persisted_totals(org_id, target_date)
        pending = await self._read_pending(org_id, target_date)
        return UsageSnapshot(
            org_id=org_id,
            period_date=target_date,
            meeting_minutes_used=total_minutes + pending["meeting_minutes"],
            meeting_minutes_limit=quota.max_meeting_minutes,
            storage_bytes_used=total_storage + pending["storage_bytes"],
            storage_bytes_limit=quota.max_storage_bytes,
            requests_used_today=today_requests + pending["requests"],
            requests_limit=quota.max_requests,
            voice_seconds_used=total_voice + pending["voice_seconds"],
            voice_seconds_limit=quota.max_voice_seconds,
            pending_redis_meeting_minutes=pending["meeting_minutes"],
            pending_redis_storage_bytes=pending["storage_bytes"],
            pending_redis_requests=pending["requests"],
            pending_redis_voice_seconds=pending["voice_seconds"],
        )

    async def check_and_consume(
        self,
        org_id: uuid.UUID,
        *,
        requests: int = 0,
        meeting_minutes: int = 0,
        storage_bytes: int = 0,
        voice_seconds: int = 0,
        period_date: date | None = None,
    ) -> None:
        if requests == 0 and meeting_minutes == 0 and storage_bytes == 0 and voice_seconds == 0:
            return

        target_date = period_date or utc_today()
        quota = await self.ensure_default_quota(org_id)
        db_minutes, db_storage, db_requests, db_voice = await self._read_persisted_totals(
            org_id, target_date
        )

        result = await redis_eval(
            self._redis,
            _RESERVE_SCRIPT,
            6,
            usage_hash_key(org_id, target_date),
            DIRTY_SET_KEY,
            base_minutes_key(org_id),
            base_storage_key(org_id),
            base_requests_key(org_id, target_date),
            base_voice_key(org_id),
            usage_dirty_member(org_id, target_date),
            str(requests),
            str(meeting_minutes),
            str(storage_bytes),
            str(voice_seconds),
            str(quota.max_requests),
            str(quota.max_meeting_minutes),
            str(quota.max_storage_bytes),
            str(quota.max_voice_seconds),
            str(db_requests),
            str(db_minutes),
            str(db_storage),
            str(db_voice),
            str(BASE_TTL_SECONDS),
        )
        if str(result[0]) != "1":
            metric = str(result[1])
            used = int(result[2])
            limit = int(result[3])
            requested_map = {
                "requests": requests,
                "meeting_minutes": meeting_minutes,
                "storage_bytes": storage_bytes,
                "voice_seconds": voice_seconds,
            }
            raise AppError(
                code="QUOTA_EXCEEDED",
                message=f"Organization quota exceeded for {metric}",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                details={
                    "metric": metric,
                    "used": used,
                    "requested": requested_map.get(metric, 0),
                    "limit": limit,
                },
            )

    async def flush_bucket(self, org_id: uuid.UUID, period_date: date) -> bool:
        raw_entries = await redis_eval(
            self._redis,
            _DRAIN_HASH_SCRIPT,
            6,
            usage_hash_key(org_id, period_date),
            DIRTY_SET_KEY,
            base_minutes_key(org_id),
            base_storage_key(org_id),
            base_requests_key(org_id, period_date),
            base_voice_key(org_id),
            usage_dirty_member(org_id, period_date),
        )
        if not raw_entries:
            return False

        deltas: dict[str, int] = {}
        for idx in range(0, len(raw_entries), 2):
            deltas[str(raw_entries[idx])] = int(raw_entries[idx + 1])

        minutes = deltas.get("meeting_minutes", 0)
        storage = deltas.get("storage_bytes", 0)
        requests = deltas.get("requests", 0)
        voice_secs = deltas.get("voice_seconds", 0)
        if minutes == 0 and storage == 0 and requests == 0 and voice_secs == 0:
            return False

        stmt = pg_insert(OrgUsage).values(
            org_id=org_id,
            period_date=period_date,
            meeting_minutes_used=minutes,
            storage_bytes_used=storage,
            requests_used=requests,
            voice_seconds_used=voice_secs,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=[OrgUsage.org_id, OrgUsage.period_date],
            set_={
                "meeting_minutes_used": (
                    OrgUsage.meeting_minutes_used + stmt.excluded.meeting_minutes_used
                ),
                "storage_bytes_used": (
                    OrgUsage.storage_bytes_used + stmt.excluded.storage_bytes_used
                ),
                "requests_used": OrgUsage.requests_used + stmt.excluded.requests_used,
                "voice_seconds_used": (
                    OrgUsage.voice_seconds_used + stmt.excluded.voice_seconds_used
                ),
                "updated_at": sa.func.now(),
            },
        )
        await self._session.execute(stmt)
        await self._session.flush()
        return True

    async def flush_org(self, org_id: uuid.UUID) -> int:
        members = await redis_smembers(self._redis, DIRTY_SET_KEY)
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
        members = await redis_smembers(self._redis, DIRTY_SET_KEY)
        flushed = 0
        for member in members:
            org_str, date_str = member.split(":", 1)
            if await self.flush_bucket(uuid.UUID(org_str), date.fromisoformat(date_str)):
                flushed += 1
        return flushed
