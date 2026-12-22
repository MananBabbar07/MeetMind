# ADR-0032: Grounded Q&A Answering, Citation Verification, and Persistence

- **Status:** Accepted
- **Context:** Unverified RAG answers can hallucinate commitments, cite fabricated timestamps, expose PII to external LLMs, or leak answers from later-deleted meetings.
- **Options considered:**
  - *Structured Pydantic Q&A (`answer`, `insufficient_evidence`, `citations`) with PII redaction to LLM, `<untrusted_transcript>` wrapping, single retry on invalid citation, explicit "not found" fallback, and `qa_sessions`/`qa_messages`/`qa_message_meetings` persistence* — Pros: prevents fabricated citations, protects PII, handles insufficient evidence honestly, enables cascade deletion of answers citing deleted meetings. Cons: occasional extra retry latency on citation mismatch.
  - *Free-form markdown answer without strict citation validation* — Pros: simpler prompt. Cons: ungrounded claims and broken UI timestamp jumps.
- **Decision:** Redact retrieved chunks using `org_policies` before LLM calls; de-redact in API responses only for callers authorized to see originals (`owner`, `admin`, or meeting `owner`/`editor`). Validate every returned citation against the exact retrieved chunk set; reject and retry once on mismatch, otherwise return `insufficient_evidence=true` (`"Not found in your meetings."`). Persist conversations in `qa_sessions`, `qa_messages`, and `qa_message_meetings`.
- **Why:** Preserves MeetMind's core guarantee: every claim is verifiable against authorized source timestamps.
- **Consequences:** Deleting a meeting removes all `qa_messages` linked through `qa_message_meetings` so no residual meeting text survives in Q&A history.
- **Revisit-when:** Multi-turn query rewriting or streaming SSE answers are added in later UI iterations.
