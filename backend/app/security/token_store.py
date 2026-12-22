import json
from dataclasses import dataclass
from typing import Literal

from redis.asyncio import Redis

from app.cache.redis import redis_eval, redis_smembers

ConsumeStatus = Literal["ok", "reused", "invalid"]

_ROTATE_SCRIPT = """
local active_key = KEYS[1]
local used_key = KEYS[2]
local family_revoked_key = KEYS[3]
local ttl = tonumber(ARGV[1])

if redis.call('EXISTS', family_revoked_key) == 1 then
  return {'reused', ''}
end

local active_val = redis.call('GET', active_key)
if active_val then
  redis.call('DEL', active_key)
  redis.call('SET', used_key, active_val, 'EX', ttl)
  return {'ok', active_val}
end

local used_val = redis.call('GET', used_key)
if used_val then
  return {'reused', used_val}
end

return {'invalid', ''}
"""


@dataclass(frozen=True, slots=True)
class RefreshConsumeResult:
    status: ConsumeStatus
    user_id: str | None = None
    family_id: str | None = None


class TokenStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def revoke_access_token(self, jti: str, ttl_seconds: int) -> None:
        if ttl_seconds > 0:
            await self._redis.set(f"revoked:access:{jti}", "1", ex=ttl_seconds)

    async def is_access_token_revoked(self, jti: str) -> bool:
        return bool(await self._redis.exists(f"revoked:access:{jti}"))

    async def store_refresh_token(
        self,
        jti: str,
        user_id: str,
        family_id: str,
        ttl_seconds: int,
    ) -> None:
        if ttl_seconds <= 0:
            return
        payload = json.dumps({"user_id": user_id, "family_id": family_id})
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.set(f"refresh:active:{jti}", payload, ex=ttl_seconds)
            pipe.sadd(f"refresh:family:{family_id}", jti)
            pipe.expire(f"refresh:family:{family_id}", ttl_seconds)
            await pipe.execute()

    async def consume_refresh_token(
        self,
        jti: str,
        family_id: str,
        ttl_seconds: int,
    ) -> RefreshConsumeResult:
        raw_result = await redis_eval(
            self._redis,
            _ROTATE_SCRIPT,
            3,
            f"refresh:active:{jti}",
            f"refresh:used:{jti}",
            f"refresh:family_revoked:{family_id}",
            str(max(1, ttl_seconds)),
        )
        status_str = str(raw_result[0])
        payload_str = str(raw_result[1])
        if status_str == "ok" and payload_str:
            parsed = json.loads(payload_str)
            return RefreshConsumeResult(
                status="ok",
                user_id=str(parsed["user_id"]),
                family_id=str(parsed["family_id"]),
            )
        if status_str == "reused":
            await self.revoke_family(family_id, max(1, ttl_seconds))
            user_id = None
            if payload_str:
                parsed = json.loads(payload_str)
                user_id = str(parsed["user_id"])
            return RefreshConsumeResult(status="reused", user_id=user_id, family_id=family_id)
        return RefreshConsumeResult(status="invalid")

    async def revoke_family(self, family_id: str, ttl_seconds: int) -> None:
        members = await redis_smembers(self._redis, f"refresh:family:{family_id}")
        async with self._redis.pipeline(transaction=True) as pipe:
            for member_jti in members:
                pipe.delete(f"refresh:active:{member_jti}")
            pipe.delete(f"refresh:family:{family_id}")
            if ttl_seconds > 0:
                pipe.set(f"refresh:family_revoked:{family_id}", "1", ex=ttl_seconds)
            await pipe.execute()
