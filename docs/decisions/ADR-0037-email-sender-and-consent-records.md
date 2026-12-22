# ADR-0037: `EmailSender` Protocol and Server-Side `consent_records`

## Status
Accepted

## Context
Phase 1/2 returned raw `invite_token` in `ENVIRONMENT=local` and only stored a boolean `meetings.consent_recorded` flag without recording who acknowledged consent, when, against which notice version, or for which capture source (`upload` vs `live`).

## Options Considered
1. **Return `invite_token` locally and keep boolean consent flag**
   - Pros: No new code.
   - Cons: Risk of leaking invitation tokens outside tests; no auditable proof of recording consent.
2. **`EmailSender` Protocol + `consent_records` table enforced before upload and live start**
   - Pros: Raw `invite_token` restricted solely to `ENVIRONMENT=test`; SMTP and console adapters decouple delivery; immutable-style `consent_records` tracks `(org_id, meeting_id, user_id, acknowledged_at, notice_version, source)` alongside audit logs.
   - Cons: Requires explicit consent acknowledgment step in API tests and UI.

## Decision
Add `app/email/` (`EmailSender`, `ConsoleEmailSender`, `SMTPEmailSender`, `FakeEmailSender`), suppress raw `invite_token` in every environment except `test`, and add `consent_records` (migration `0004`) enforced by `ConsentService.ensure_consent` before upload and live start.

## Why
Closes Phase 1/3 security carry-overs and ensures provable compliance for both uploaded and live-captured audio.

## Consequences
- Local dev logs invitation delivery metadata (never raw token) via `ConsoleEmailSender`; prod configures `EMAIL_BACKEND=smtp`.
- `POST /meetings` with `consent_recorded=true` writes an `upload` consent record; live sessions require an explicit `consent_notice_version` on `{type:"start"}`.

## Revisit When
Adding transactional email providers (Postmark/SES) or per-participant multi-party external consent signing.
