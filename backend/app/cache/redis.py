from collections.abc import AsyncIterator, Awaitable
from typing import Any, cast

from redis.asyncio import Redis

from app.config import get_settings

_redis_client: Redis | None = None


def create_redis_client(url: str) -> Redis:
    return Redis.from_url(url, decode_responses=True)


def get_redis_client() -> Redis:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = create_redis_client(settings.redis_url)
    return _redis_client


async def close_redis_client() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


async def get_redis() -> AsyncIterator[Redis]:
    yield get_redis_client()


async def redis_ping(client: Redis) -> bool:
    result = await cast(Awaitable[bool], client.ping())
    return bool(result)


async def redis_eval(client: Redis, script: str, numkeys: int, *keys_and_args: str) -> list[Any]:
    raw = await cast(Awaitable[list[Any]], client.eval(script, numkeys, *keys_and_args))
    return list(raw)


async def redis_smembers(client: Redis, key: str) -> set[str]:
    raw = await cast(Awaitable[set[str]], client.smembers(key))
    return {str(item) for item in raw}


async def redis_hgetall(client: Redis, key: str) -> dict[str, str]:
    raw = await cast(Awaitable[dict[str, str]], client.hgetall(key))
    return {str(k): str(v) for k, v in raw.items()}


async def redis_srem(client: Redis, key: str, *members: str) -> int:
    result = await cast(Awaitable[int], client.srem(key, *members))
    return int(result)
