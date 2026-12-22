# ADR-0003: Auth and Token Strategy

- **Status:** Accepted
- **Context:** Clients (future web app and API callers) need stateless fast request authentication alongside instant logout revocation and refresh token theft detection.
- **Options considered:**
  - *Short-lived JWT access + rotating JWT refresh tokens with Redis revocation/family tracking* — Pros: fast verification, instant logout via `jti` blocklist, automatic refresh replay detection via family revocation, automatic TTL cleanup. Cons: Redis becomes a runtime dependency for auth checks.
  - *Pure stateless JWT without revocation* — Pros: no Redis lookup. Cons: cannot revoke compromised tokens or implement real logout.
  - *Server-side opaque session cookies only* — Pros: simple revocation. Cons: less ergonomic for API/CLI clients and future desktop/WebSocket token clients.
- **Decision:** Mint 15-minute `HS256` JWT access tokens and 7-day rotating JWT refresh tokens with a `family_id`. Track revoked access `jti`s and active/used refresh `jti`s in Redis using an atomic Lua rotation script.
- **Why:** Balances strong security (instant revocation + reuse detection) with low latency and zero extra Postgres session tables.
- **Consequences:** Redis outages block authenticated endpoints (fail-closed) and readiness checks report degraded. Reuse of any rotated refresh token immediately invalidates the entire family and logs `auth.refresh.reuse_detected`.
- **Revisit-when:** Multiple independent services need to verify JWTs without sharing a symmetric secret (migrate to `RS256` or `EdDSA` with JWKS).
