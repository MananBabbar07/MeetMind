# ADR-0044: Redis Rate Limiting, Security Headers, and CI Security Scanners

## Status
Accepted

## Context
Production exposure introduces credential stuffing on `/auth/*`, upload abuse, Q&A cost-amplification attacks, clickjacking, MIME sniffing, and accidental secret or dependency vulnerability regressions.

## Options Considered
1. **Rely solely on upstream reverse-proxy rate limits**
   - Pros: Less app code.
   - Cons: No per-org/per-user scoping on upload or Q&A; lost in dev/direct tests.
2. **Atomic Redis Lua rate limiter (`app/security/rate_limit.py`) + API/Next.js/Caddy security headers + CI scanners**
   - Pros: Atomic `INCR` + `EXPIRE` per bucket (`auth`, `upload`, `qa`, `ws`), consistent `429 RATE_LIMIT_EXCEEDED` error envelope, strict `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, CSP on web, and `pip-audit`, `npm audit`, `trivy`, `gitleaks` in CI.
   - Cons: Tiny Redis roundtrip per guarded endpoint.

## Decision
Add `enforce_rate_limit` to auth/upload/Q&A routes (env-configurable limits), security headers in `RequestContextMiddleware`, `web/next.config.mjs`, and `infra/caddy/Caddyfile`, plus CI security scan jobs.

## Why
Enforces defense in depth consistently across local, Docker, and production environments.

## Consequences
- Limits can be tuned or disabled for isolated benchmarks via `RATE_LIMIT_ENABLED` / `RATE_LIMIT_*_PER_MINUTE`.
- Permissions-Policy permits `microphone=(self)` and `display-capture=(self)` only for same-origin `/live` and `/ask`.

## Revisit When
Edge WAF / Cloudflare rate limiting is added ahead of Caddy (keep app-layer per-org limits as fallback).
