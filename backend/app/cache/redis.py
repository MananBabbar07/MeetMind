from collections.abc import AsyncIterator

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
