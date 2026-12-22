# ADR-0025: Guardrails (Reversible PII Vault and Prompt-Injection Quarantine)

- **Status:** Accepted
- **Context:** Transcripts contain sensitive PII and untrusted user speech that could attempt prompt injection against extraction agents or judges.
- **Options considered:**
  - *Presidio PII redaction with server-side reversible vault (`pii_redaction_mappings`) + heuristic/optional-LLM injection quarantine + delimited untrusted-data blocks* — Pros: originals never sent to LLMs, authorized reviewers can still view originals post-approval, quarantined segments are surfaced explicitly rather than silently dropped or executed, zero external calls required for heuristic checks. Cons: vault rows require tenant-scoped retention cleanup.
  - *One-way irreversible redaction only* — Pros: simpler schema. Cons: destroys real names/dates needed in approved action items.
  - *Pass raw transcripts to LLM with a system prompt warning* — Pros: zero preprocessing. Cons: fails both PII compliance and prompt-injection defense.
- **Decision:** Apply PII handling (`redact` / `mask` / `off`) driven by `org_policies` before every LLM call using a `PIIRedactor` Protocol (Presidio adapter in `worker-ml` + deterministic regex fallback/stub for lean runtime/tests). Store encrypted/scoped reversible token mappings per meeting in `pii_mappings` (never returned to LLMs). Run heuristic + optional LLM injection detection; flagged segments set `is_quarantined=true` and `quarantine_reason`, are excluded from agent input, and appear in reviewer views. Wrap all transcript inputs in explicit `<untrusted_transcript>...</untrusted_transcript>` blocks instructing models never to follow instructions inside.
- **Why:** Enforces defense-in-depth for both privacy and prompt security while preserving usability for authorized humans.
- **Consequences:** Migration `0002` adds `pii_mode` to `org_policies`, `pii_mappings` table, and quarantine fields on `transcript_segments`.
- **Revisit-when:** Regulatory compliance (HIPAA/SOC2) requires envelope encryption with per-org KMS keys on `pii_mappings`.
