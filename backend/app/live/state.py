import json
import uuid
from dataclasses import asdict, dataclass, field

from redis.asyncio import Redis

from app.cache.redis import redis_eval, redis_srem

STATE_PREFIX = "live:state:"
ACTIVE_ORG_PREFIX = "live:active:"


@dataclass
class LiveSessionState:
    meeting_id: str
    org_id: str
    user_id: str
    last_seq: int = 0
    acked_seq: int = 0
    cursor_ms: int = 0
    caption_sequence: int = 0
    window_seconds: int = 8
    emitted_candidate_keys: list[str] = field(default_factory=list)
    chunk_keys: list[str] = field(default_factory=list)
    recent_captions: list[dict[str, object]] = field(default_factory=list)
    last_agent_ms: int = 0
    status: str = "recording"


_CLAIM_SLOT_SCRIPT = """
local key = KEYS[1]
local member = ARGV[1]
local limit = tonumber(ARGV[2])
local ttl = tonumber(ARGV[3])
if redis.call('SISMEMBER', key, member) == 1 then
  redis.call('EXPIRE', key, ttl)
  return {'1'}
end
local count = redis.call('SCARD', key)
if count >= limit then
  return {'0'}
end
redis.call('SADD', key, member)
redis.call('EXPIRE', key, ttl)
return {'1'}
"""


class LiveStateStore:
    def __init__(self, redis: Redis, ttl_seconds: int = 600) -> None:
        self._redis = redis
        self._ttl = ttl_seconds

    def _state_key(self, meeting_id: uuid.UUID | str) -> str:
        return f"{STATE_PREFIX}{meeting_id}"

    def _org_key(self, org_id: uuid.UUID | str) -> str:
        return f"{ACTIVE_ORG_PREFIX}{org_id}"

    async def claim_slot(
        self,
        org_id: uuid.UUID,
        meeting_id: uuid.UUID,
        max_concurrent: int,
    ) -> bool:
        raw = await redis_eval(
            self._redis,
            _CLAIM_SLOT_SCRIPT,
            1,
            self._org_key(org_id),
            str(meeting_id),
            str(max_concurrent),
            str(self._ttl),
        )
        return bool(raw) and str(raw[0]) == "1"

    async def release_slot(self, org_id: uuid.UUID, meeting_id: uuid.UUID) -> None:
        await redis_srem(self._redis, self._org_key(org_id), str(meeting_id))

    async def load(self, meeting_id: uuid.UUID) -> LiveSessionState | None:
        raw = await self._redis.get(self._state_key(meeting_id))
        if not raw:
            return None
        data = json.loads(raw)
        return LiveSessionState(
            meeting_id=str(data["meeting_id"]),
            org_id=str(data["org_id"]),
            user_id=str(data["user_id"]),
            last_seq=int(data.get("last_seq", 0)),
            acked_seq=int(data.get("acked_seq", 0)),
            cursor_ms=int(data.get("cursor_ms", 0)),
            caption_sequence=int(data.get("caption_sequence", 0)),
            window_seconds=int(data.get("window_seconds", 8)),
            emitted_candidate_keys=list(data.get("emitted_candidate_keys", [])),
            chunk_keys=list(data.get("chunk_keys", [])),
            recent_captions=list(data.get("recent_captions", [])),
            last_agent_ms=int(data.get("last_agent_ms", 0)),
            status=str(data.get("status", "recording")),
        )

    async def save(self, state: LiveSessionState) -> None:
        await self._redis.set(
            self._state_key(state.meeting_id),
            json.dumps(asdict(state)),
            ex=self._ttl,
        )

    async def delete(self, meeting_id: uuid.UUID) -> None:
        await self._redis.delete(self._state_key(meeting_id))
