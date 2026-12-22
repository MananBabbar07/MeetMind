# Batch Post-Meeting Pipeline

## Stage Overview

```mermaid
flowchart LR
    Created["created"] -->|POST /upload| Uploaded["uploaded"]
    Uploaded --> Norm["1. normalize"]
    Norm --> Trans["2. transcribe"]
    Trans --> Diar["3. diarize + align"]
    Diar --> Guard["4. guardrails"]
    Guard --> Agents["5. agents (map-reduce)"]
    Agents --> Rev["6. reviewer"]
    Rev --> Judge["7. judge"]
    Judge --> Wait["8. awaiting_approval"]
    Wait -->|POST /finalize| Fin["finalized (+ embeddings)"]
    Norm & Trans & Diar & Guard & Agents & Rev & Judge -.error.-> Fail["failed"]
    Fail -.retry/resume.-> Uploaded
```

| # | Stage | Meeting Status | Queue | Idempotency & Behavior |
| --- | --- | --- | --- | --- |
| 1 | `normalize` | `uploaded` | `ml` | Converts upload to 16 kHz mono PCM WAV via `ffmpeg` (fallback `WavPassThroughNormalizer` when `ffmpeg` absent); keeps original object |
| 2 | `transcribe` | `transcribing` | `ml` | Runs `faster-whisper` (`small`, `int8`, CPU default) with word timestamps, Silero VAD filter, language auto-detect; replaces prior batch transcript |
| 3 | `diarize` | `diarizing` | `ml` | Runs `pyannote.audio` 3.1 when `HF_TOKEN` is set; degrades gracefully to `"Speaker"` (`skipped_no_token` / `failed_fallback`), aligns words by max overlap |
| 4 | `guardrails` | `diarizing` | `ml` | Runs prompt-injection detector (quarantines flagged segments) and PII redaction (`redact`/`mask`/`off`) storing reversible tokens in `pii_mappings` |
| 5 | `agents` | `analyzing` | `ml` | Runs `summarizer`, `action_item`, `decision`, `open_question`, `sentiment` with chunking, deduplication, and strict timestamp citation validation |
| 6 | `reviewer` | `reviewing` | `ml` | Independently checks each item against cited transcript span (`supported`, `partially_supported`, `unsupported`) |
| 7 | `judge` | `reviewing` | `ml` | Scores `faithfulness`, `specificity`, `completeness` (0-1) using distinct prompt and optional `JUDGE_LLM_*` model; flags `needs_review` below org threshold |
| 8 | `awaiting_approval` | `awaiting_approval` | `ml` | Hands verified outputs to human review queue |
| 9 | `finalize` | `finalized` | `default` | Triggered via `POST /finalize`; marks items finalized (immutable except via new edit revisions) and writes speaker-turn chunk + approved item vectors to `embeddings` |

## Resumability & Retries

- Every run creates a `pipeline_jobs` row (`attempt = prior_count + 1`).
- Every stage creates a `pipeline_stage_runs` row recording `status`, `duration_ms`, `error_message`, and `metadata_json`.
- Calling `POST /meetings/{id}/process` (`force=false`, default) skips every stage that already has a `completed` row for that meeting and records a `skipped` entry.
- Calling `POST /meetings/{id}/process?force=true` re-executes all stages from scratch.
- If a stage fails, the job and meeting transition to `failed` with the failing stage and error captured on both `pipeline_stage_runs.error_message` and `meeting_status_transitions.reason`.

## Failure Modes & Mitigations

| Failure Mode | Mitigation |
| --- | --- |
| Invalid or spoofed audio upload | Extension + magic-byte validation (`wav`, `mp3`, `m4a`, `ogg`, `webm`, `mp4`) + size limit before storage |
| Missing `HF_TOKEN` or `pyannote` crash | Degrades gracefully to `"Speaker"`, records `diarization_status`, never fails job |
| Transient LLM HTTP 429/5xx | Exponential backoff retries (`LLM_MAX_RETRIES`) in `OpenAICompatibleProvider` / `OllamaProvider` |
| Malformed LLM JSON output | `complete_structured` feeds validation error back for repair attempt before failing stage |
| Hallucinated/uncited extracted item | `validate_citation` rejects items lacking valid `segment_ids` or out-of-bounds timestamps before DB insert |
| Prompt injection in spoken transcript | Flagged segments quarantined (`is_quarantined=true`), excluded from agent inputs, wrapped in `<untrusted_transcript>` |
| Duplicate items across long chunks | Jaccard token-set deduplication (`similarity_threshold=0.8`) after map phase |
| Quota exceeded on upload | Atomic Redis Lua reserve script rejects upload with `429 QUOTA_EXCEEDED` before storing object |

## Observability Minimum (Phase 2)

- Structured JSON logs include `job_id`, `meeting_id`, `stage`, `attempt`, `duration_ms`, and `error`.
- Every LLM call writes a row to `llm_usage` (`agent_name`, `provider`, `model`, `prompt_version`, `prompt_tokens`, `completion_tokens`, `cost_usd`, `latency_ms`).
- `GET /meetings/{id}/status` aggregates total LLM calls, tokens, and estimated USD cost alongside stage durations and transitions.
