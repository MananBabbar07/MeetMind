# Web Frontend (`web/`)

## Stack & Structure

Next.js 15 App Router, TypeScript strict (`noUncheckedIndexedAccess`, zero `any`, zero `@ts-ignore`, zero comments), Tailwind CSS, shadcn-style accessible components, TanStack Query, `openapi-typescript`, Vitest, Playwright.

- `src/app/api/auth/*`: BFF route handlers (`login`, `register`, `refresh`, `logout`, `session`)
- `src/app/api/backend/[...path]/route.ts`: same-origin proxy to FastAPI backend
- `src/app/login`, `src/app/register`: authentication pages
- `src/app/meetings`, `src/app/meetings/[id]`: list/upload with `RecordingConsentNotice`, polling status (ADR-0035), transcript with jump-to-timestamp (`?t=<ms>`) & quarantine markers, items review/edit/revision history, finalize, delete (owner/admin)
- `src/app/ask`: text & `MediaRecorder` voice Q&A, `text`/`speech` delivery, clickable timestamp citations, audio playback, session history
- `src/app/orgs`: org creation, switcher, invitations, role management
- `src/app/admin`: quotas/usage, Cohen's kappa dashboard, retention/PII/judge policies, audit log viewer
- `scripts/generate-api.mjs`: regenerates `src/lib/api-types.ts` from FastAPI `/openapi.json`

## Auth Flow (BFF Pattern)

1. Client submits credentials to `/api/auth/login` (or `/register`).
2. Next route handler forwards to FastAPI `/api/v1/auth/login`, stores `refresh_token` in an `httpOnly`, `SameSite=Lax` cookie (`Secure` when `COOKIE_SECURE=true`), and returns `access_token` to client memory.
3. Client attaches in-memory `Authorization: Bearer` header to `/api/backend/*`.
4. On `401` or reload, client refreshes seamlessly through `/api/auth/refresh` or `/api/auth/session`.
5. Phase 4 browser extension will call FastAPI `/api/v1/auth/*` directly rather than the BFF cookie proxy.

## Commands

```bash
npm run generate:api
npm run lint
npm run typecheck
npm run format:check
npm test
npm run build
npx playwright test
```
