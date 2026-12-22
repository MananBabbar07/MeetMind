from fastapi import status
from redis.asyncio import Redis

from app.cache.redis import redis_eval
from app.errors import AppError

_RATE_LIMIT_SCRIPT = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local window_s = tonumber(ARGV[2])
local current = redis.call('INCR', key)
if current == 1 then
  redis.call('EXPIRE', key, window_s)
end
if current > limit then
  return {'0', tostring(current)}
end
return {'1', tostring(current)}
"""


async def check_rate_limit(
    redis: Redis,
    *,
    bucket: str,
    identifier: str,
    limit: int,
    window_seconds: int = 60,
) -> bool:
    if limit <= 0:
        return True
    key = f"rl:{bucket}:{identifier}"
    raw = await redis_eval(redis, _RATE_LIMIT_SCRIPT, 1, key, str(limit), str(window_seconds))
    return bool(raw) and str(raw[0]) == "1"


async def enforce_rate_limit(
    redis: Redis,
    *,
    bucket: str,
    identifier: str,
    limit: int,
    window_seconds: int = 60,
) -> None:
    allowed = await check_rate_limit(
        redis,
        bucket=bucket,
        identifier=identifier,
        limit=limit,
        window_seconds=window_seconds,
    )
    if not allowed:
        raise AppError(
            code="RATE_LIMIT_EXCEEDED",
            message=f"Rate limit exceeded for {bucket}",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )
