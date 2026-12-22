# ADR-0027: Human Approval Workflow, Edit History, and Cohen's Kappa

- **Status:** Accepted
- **Context:** Organizations differ on which AI outputs need human sign-off, finalized items must stay auditable, and judge accuracy must be calibrated continuously against human judgment.
- **Options considered:**
  - *Explicit approve/edit/reject/bulk-approve endpoints + `item_revisions` + `human_labels` doubling as kappa ground truth* — Pros: immutable finalized history via revisions, zero extra manual labeling effort (every human approve/reject records a label), per-org/per-agent Cohen's kappa computation. Cons: extra revision table.
  - *In-place row overwrite on edit* — Pros: simpler update query. Cons: destroys original AI output needed for audit and eval comparison.
- **Decision:** Gate approval transitions using `org_policies.require_approval_agents` and existing RBAC/meeting-permission dependencies. Record every edit in `item_revisions` and every approve/reject decision in `human_labels`. Once a meeting is `finalized`, edits create new revisions and trigger re-embedding into `embeddings`. Provide a Cohen's kappa calculator exposed via API and CLI.
- **Why:** Turns routine review workflow directly into a continuous quality feedback loop.
- **Consequences:** Cohen's kappa returns `null` with a clear `reason` when sample size is insufficient or all labels fall in one class (undefined variance).
- **Revisit-when:** Multi-reviewer consensus workflows require inter-annotator kappa across multiple humans.
