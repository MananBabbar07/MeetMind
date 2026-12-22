# ADR-0026: Multi-Agent Extraction, Reviewer, and Independent Judge

- **Status:** Accepted
- **Context:** Single-pass summarization hallucinates commitments and mixes extraction with self-validation. Long transcripts exceed small local model context windows.
- **Options considered:**
  - *Focused per-task agents (`summarizer`, `action_item`, `decision`, `open_question`, `sentiment`) with map-reduce chunking, deduplication, separate `reviewer`, and independent `judge` (`JUDGE_LLM_*`)* — Pros: small testable prompts, versioned prompt files (`app/agents/prompts/*`), strict Pydantic validation rejecting uncited items, independent verification rubric/model, clear precision/recall metrics per agent. Cons: more LLM calls per meeting (mitigated by batch async execution and cost tracking).
  - *One giant prompt returning summary + items + self-scores* — Pros: fewer calls. Cons: poor recall on long meetings, sycophantic self-grading, brittle JSON parsing.
- **Decision:** Implement each agent as a small module with a versioned prompt file, Pydantic schema, chunk-and-dedupe map-reduce runner, and strict timestamp citation validation (`segment_ids` + `start_ms`/`end_ms` within meeting bounds). Run `reviewer` (`supported` / `partially_supported` / `unsupported` + reason) followed by `judge` (faithfulness, specificity, completeness `0-1` + rationale using a distinct rubric and optional `JUDGE_LLM_*` model). Items below `org_policies.judge_threshold` are flagged `needs_review=true`.
- **Why:** Directly addresses MeetMind's core value proposition: verified, timestamp-grounded meeting intelligence.
- **Consequences:** `prompt_version`, `judge_model`, sub-scores, `review_verdict`, and `review_reason` are persisted with every extracted item.
- **Revisit-when:** Latency/cost requires batching related low-risk extractions (e.g., sentiment alongside segment pass).
