# MeetMind Project Specification

## Problem Statement

Meetings generate decisions, commitments, and open questions that teams fail to capture reliably. Existing AI note-takers produce unverified summaries without checking claims against source timestamps, enforcing fine-grained access control, or letting users query organizational history with verifiable citations.

## Resume Line

Built MeetMind, a multi-tenant AI meeting intelligence platform (FastAPI, PostgreSQL/pgvector, Redis, Celery) with live and batch STT/diarization, PII-redacted multi-agent extraction verified by an LLM judge against timestamps, RBAC-scoped voice Q&A, and CI eval gates.

## System Pipelines

### Post-Meeting Batch Pipeline (Phase 2 — Core)
1. Upload audio recording (enforces org minute and storage quotas).
2. Full re-transcription with `faster-whisper` using higher-accuracy settings.
3. Speaker diarization with `pyannote.audio`, aligned to `meeting_participants`.
4. Guardrails before every LLM call: Microsoft Presidio PII redaction (per `org_policies.redacted_entity_types`) and prompt-injection checks on transcript text.
5. Extraction agents (strict Pydantic schemas): summarizer, action items, decisions, open questions, sentiment. Every extracted item must cite transcript timestamps and a source quote.
6. Reviewer agent and LLM judge score each output against cited timestamps; agreement tracked via Cohen's kappa against human labels.
7. Human approval/edit workflow for agents listed in `org_policies.require_approval_agents`.
8. Embedding generation and storage in PostgreSQL `embeddings` (`pgvector`).

### Voice Q&A Pipeline (Phase 3)
1. Whisper STT converts spoken question to text (text input supported directly; answers during live meetings are text-only).
2. Permission-aware retrieval over `embeddings` scoped to the caller's org membership and `meeting_permissions`.
3. Provider-agnostic LLM synthesizes a grounded answer with timestamp citations.
4. Piper TTS renders spoken audio for non-live voice queries.

### Live Pipeline (Phase 4 — Reuses Batch Core)
1. WebSocket gateway ingests 16 kHz PCM audio with reconnection and resumable state in Redis.
2. Silero VAD segments speech; `faster-whisper` (`base`/`small`) transcribes with a rolling window targeting 2-4 s captions.
3. Every 60-90 s, batch guardrails and extraction agents run over the recent window; the LLM judge filters outputs so only items above `org_policies.live_confidence_threshold` appear live.
4. Ending the meeting triggers the full Phase 2 post-meeting pipeline to replace live approximations with final verified outputs.

## Guardrails & Policies

- Presidio PII redaction runs before any LLM call.
- Prompt-injection detection inspects untrusted transcript text before prompt assembly.
- LLM judge scores every extracted item; judge agreement measured via Cohen's kappa against human labels.
- Pydantic schemas validate all LLM inputs/outputs; action items, decisions, and open questions must include `timestamp_start_ms`, `timestamp_end_ms`, and `source_quote`.
- Per-org policies (`org_policies`) configure redacted entity types, approval-gated agents, judge toggle, live threshold, consent requirement, and retention days.

## Observability & Evaluations

- OpenTelemetry distributed tracing plus Langfuse tracking per-agent latency, token cost, and judge score.
- CI evaluation suite over labeled meetings that fails the build if WER, extraction precision/recall, or judge Cohen's kappa regress.

## Known Limits & Design Mitigations

| Limit | Design Mitigation |
| --- | --- |
| Weak live diarization | Display generic `"Speaker"` / mic-vs-others live; run `pyannote.audio` post-meeting |
| Live quality < post-meeting quality | Clearly mark live outputs as provisional; overwrite with batch pipeline results after meeting ends |
| Web/desktop-first | No browser extension in initial scope; capture via web client upload/WebSocket |
| Recording consent required | Mandatory visible recording indicator and consent notice; `consent_recorded` on `meetings` and `consent_given` on `meeting_participants` |
| CPU load | Use `base`/`small` Whisper live and larger model asynchronously on batch worker |
| Free-tier LLM rate limits | Provider-agnostic `LLMProvider` interface configured via env vars supporting local (`ollama`) and hosted (`openai`) backends |

## Build Order

1. Auth, orgs, RBAC, meeting permissions, audit log, quotas, full schema (Phase 1)
2. Upload, STT, diarization, job pipeline (Phase 2)
3. Agents, reviewer, judge, guardrails (Phase 2)
4. RAG and voice Q&A (Phase 3)
5. Live WebSocket pipeline and UI (Phase 4)
6. Observability, evals in CI, load testing, deploy (Phase 4)
