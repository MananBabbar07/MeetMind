# ADR-0041: Live-to-Batch Handoff and Advisory-Only Live Items

## Status
Accepted

## Context
Live ASR (`base`, 2-channel `"You"`/`"Others"`) has lower quality than Phase 2 batch processing (`small`, pyannote diarization, full-context review/judge). Showing live items as final or indexing them in pgvector would pollute RAG with lower-quality, unreviewed outputs.

## Options Considered
1. **Persist live items directly into `action_items`/`decisions` as drafts**
   - Pros: Reuses tables directly.
   - Cons: Risks accidental approval/embedding/leakage into batch review views.
2. **Emit live items as advisory-only WS candidates; persist raw PCM + `live_draft` transcript; hand off to Phase 2 batch on stop**
   - Pros: Clear trust boundary — live items are NEVER finalized, NEVER embedded, NEVER shown as approved. Batch pipeline produces authoritative transcript and marks `live_draft` `is_superseded=true`.
   - Cons: Brief batch processing delay after stopping a meeting.

## Decision
Persist chunked raw PCM objects in Storage (`meetings/{org_id}/{meeting_id}/live_chunks/...`), store captions in a `Transcript(kind=LIVE)` draft, emit `item_candidate` strictly with `advisory_only=true` after reusing existing guardrails/agents/judge on the rolling window, and on stop (or disconnect grace expiry) assemble a single 16 kHz mono WAV, attach it to the meeting, and enqueue Phase 2 batch processing. When batch completes, `live_draft.is_superseded = True`.

## Why
Delivers real-time value while guaranteeing post-meeting accuracy and RAG purity.

## Consequences
- Live agent cycles reuse existing `app/agents/*`, `app/guardrails/*`, and `app/agents/judge.py` with zero forked extraction code.
- Org `live_confidence_threshold` filters candidates before emission.

## Revisit When
Streaming diarization and incremental verification reach parity with offline batch accuracy.
