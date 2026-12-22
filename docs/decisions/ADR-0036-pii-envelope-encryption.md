# ADR-0036: Envelope Encryption for `pii_mappings`

## Status
Accepted

## Context
Phase 2 stored reversible PII placeholders and their plaintext originals in `pii_mappings.original_value`. A database dump, read replica compromise, or backup leak would expose raw emails, names, phone numbers, and SSNs directly.

## Options Considered
1. **Keep plaintext in PostgreSQL with disk encryption only**
   - Pros: Zero application complexity.
   - Cons: Any SQL read/dump/backup exposes raw PII; fails least-privilege defense in depth.
2. **Single static AES key encrypting every row directly**
   - Pros: Simple implementation.
   - Cons: Re-encryption needed on rotation; weaker blast-radius isolation.
3. **AES-256-GCM envelope encryption behind `KeyProvider` Protocol**
   - Pros: Random per-row 256-bit DEK wrapped by active KEK; `key_id` stored per row enables seamless zero-downtime key rotation; Protocol cleanly swaps env keys for KMS/Vault later.
   - Cons: Adds `cryptography` dependency and ~80 lines of code.

## Decision
Implement `KeyProvider` (`backend/app/security/encryption.py`) with `EnvKeyProvider` using AES-256-GCM envelope encryption (`ciphertext`, `nonce`, `wrapped_dek`, `key_id`), dropping plaintext `original_value` in Alembic migration `0004_phase4_hardening_and_live`.

## Why
Eliminates plaintext PII at rest in Postgres and backups while enabling zero-downtime key rotation via `PII_ENCRYPTION_KEYS` and `PII_ACTIVE_KEY_ID`.

## Consequences
- `staging` and `production` refuse to start PII encrypt/decrypt if `PII_ENCRYPTION_KEYS` is unset.
- `local` and `test` derive a deterministic dev key from `JWT_SECRET_KEY` so CI and Compose run without extra setup.
- Existing `pii_mappings` rows are cleared during upgrade to avoid carrying unencrypted originals.

## Revisit When
Deploying to multi-region cloud environments where AWS KMS, GCP KMS, or HashiCorp Vault should implement `KeyProvider`.
