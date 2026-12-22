# ADR-0040: Versioned Live WebSocket Protocol and Resumable Redis State

## Status
Accepted

## Context
Browser connections drop transiently during meetings. Passing JWTs in query strings leaks credentials into proxy and access logs. Clients also need mid-session token refresh when 15-minute access JWTs expire.

## Options Considered
1. **Query-string JWT + stateless reconnect**
   - Pros: Fewer messages.
   - Cons: Logs leak JWTs; drops lose captions/candidates and cause duplicate extractions.
2. **First-message auth, in-band refresh, monotonic `seq`, Redis resumable state (TTL 600s)**
   - Pros: Zero secrets in URLs; seamless 15-min refresh; idempotent resume via `last_seq`; dedup state persists across reconnects; 60s disconnect grace timer protects batch handoff.
   - Cons: Requires small state manager and Pydantic message union.

## Decision
Define protocol `v1` in `backend/app/live/protocol.py` and `docs/LIVE_PROTOCOL.md`: first-message `{type:"auth", token}`, `{type:"start"}`, `{type:"refresh"}`, `{type:"ack"}`, `{type:"question"}`, `{type:"stop"}`, binary `[4B seq BE][1B channel][PCM16]`, and Redis-persisted state (`live:state:{meeting_id}`, TTL `LIVE_STATE_TTL_SECONDS=600`).

## Why
Eliminates URL token leaks, supports long meetings seamlessly, and allows deterministic resumption after network drops.

## Consequences
- Both `backend/app/live/protocol.py` and `web/src/lib/live-client/protocol.ts` mirror the same message union.
- Malformed JSON or short binary frames emit `{type:"error", code:"INVALID_FRAME"}` without crashing the gateway.

## Revisit When
Multi-region WS routing is introduced (requires Redis Streams or sticky routing).
