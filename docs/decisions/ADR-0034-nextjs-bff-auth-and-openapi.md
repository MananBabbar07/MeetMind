# ADR-0034: Next.js BFF Auth Pattern and OpenAPI Client Generation

- **Status:** Accepted
- **Context:** The web frontend (`web/`) needs secure session storage without exposing refresh tokens to XSS, strict end-to-end TypeScript types matching FastAPI, and seamless compatibility with the future Phase 4 browser extension.
- **Options considered:**
  - *Next.js App Router BFF route handlers storing `refresh_token` in an `httpOnly` cookie + in-memory short-lived `access_token` + `openapi-typescript` generated types* — Pros: refresh token inaccessible to JS, eliminates browser CORS issues via same-origin proxy `/api/backend/[...path]`, generated types catch API drift in CI. Cons: slightly more Next route-handler boilerplate.
  - *Store both tokens in `localStorage`* — Pros: minimal setup. Cons: XSS exposes long-lived refresh tokens.
- **Decision:** Implement `/api/auth/{login,register,refresh,logout,session}` and `/api/backend/[...path]` in Next.js App Router. Store `refresh_token` in an `httpOnly`, `SameSite=Lax` (`Secure` in production) cookie and keep `access_token` solely in client memory. Generate `web/src/lib/api-types.ts` via `openapi-typescript` from FastAPI's OpenAPI schema and verify freshness in CI. **Note:** the Phase 4 browser extension will authenticate against the same backend `/api/v1/auth/*` JWT endpoints directly rather than the BFF cookie proxy.
- **Why:** Strong browser security posture with zero runtime drift between backend schemas and frontend hooks.
- **Consequences:** Frontend auth state refreshes transparently on 401 or initial load via `/api/auth/session`.
- **Revisit-when:** Multi-region edge deployments need shared cookie domain configuration.
