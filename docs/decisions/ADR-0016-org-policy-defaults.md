# ADR-0016: Per-Organization Guardrail Policy Defaults

- **Status:** Accepted
- **Context:** MeetMind must enforce safe defaults around PII redaction, LLM judge verification, human approval, live display confidence, recording consent, and data retention before any AI pipeline runs.
- **Options considered:**
  - *Secure-by-default `org_policies` row created automatically with every org* — Pros: zero unconfigured tenants, immediate API visibility and configurability before Phase 2. Cons: owners who want looser settings must opt out explicitly.
  - *Global env flags only* — Pros: simpler schema. Cons: fails multi-tenant compliance where orgs have differing PII and approval requirements.
- **Decision:** Provision an `org_policies` row upon org creation with `pii_redaction_enabled=true`, default entities (`PERSON`, `EMAIL_ADDRESS`, `PHONE_NUMBER`, `CREDIT_CARD`, `US_SSN`), `require_approval_agents=["action_item","decision"]`, `judge_enabled=true`, `live_confidence_threshold=0.75`, `consent_required=true`, and `retention_days=365`.
- **Why:** Enforces privacy-by-default and human-in-the-loop verification from day one while keeping policy mutable by org `owner`/`admin`.
- **Consequences:** Phase 2 and Phase 4 pipelines read `org_policies` directly prior to redaction, judge gating, and approval transitions.
- **Revisit-when:** Additional guardrails (e.g., prompt-injection severity threshold or per-meeting retention overrides) are introduced in Phase 2/4.
