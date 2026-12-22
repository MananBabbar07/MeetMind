# Live WebSocket Protocol (`v1`)

Endpoint: `WS /api/v1/live/ws`

## Design Principles

- **Never pass tokens in query strings.** Authentication occurs via the first JSON message.
- **Versioned, Pydantic-typed envelopes** (`protocol_version: "1"`).
- **Two tagged audio channels:** `mic` -> `"You"`, `tab` -> `"Others"`. Real multi-speaker diarization happens post-meeting in the Phase 2 batch pipeline.
- **Resumable state in Redis** (TTL `600s` default): `last_seq`, rolling window cursor, emitted candidate IDs, live captions count, active window seconds.

## Connection Lifecycle

```mermaid
sequenceDiagram
    participant C as Web Client (live-client)
    participant G as FastAPI WS Gateway
    participant R as Redis State & Quotas
    participant V as Voice Service (/live/transcribe-window)
    participant S as Storage (Chunked PCM)

    C->>G: Connect /api/v1/live/ws
    C->>G: {"type":"auth","token":"<jwt>"}
    G-->>C: {"type":"status","state":"authenticated"}
    C->>G: {"type":"start","meeting_id":"...","consent_notice_version":"2026-01","last_seq":0}
    G->>R: Check live quota + org concurrency + save state
    G-->>C: {"type":"status","state":"recording"} or {"type":"session_resumed",...}
    loop Real-time audio
        C->>G: Binary frame [4B seq BE][1B channel: 0=mic,1=tab][PCM16 16kHz LE]
        G->>S: Persist raw chunk periodically
        G->>V: POST /live/transcribe-window (VAD + faster-whisper)
        G-->>C: caption_partial / caption_final
        opt Backpressure
            G-->>C: {"type":"degraded","reason":"queue_backpressure","window_seconds":16}
        end
        opt Every LIVE_AGENT_INTERVAL_SECONDS (75s)
            G-->>C: {"type":"item_candidate",...} (advisory only)
        end
        C->>G: {"type":"ack","last_seq":N}
    end
    C->>G: {"type":"question","text":"..."}
    G-->>C: {"type":"qa_answer","answer":"...","citations":[...]}
    C->>G: {"type":"refresh","token":"<new_jwt>"}
    C->>G: {"type":"stop"}
    G->>S: Assemble WAV from raw chunks & enqueue batch pipeline
    G-->>C: {"type":"status","state":"handoff_enqueued"}
```

## Binary Audio Frame Layout

| Offset | Length | Type | Meaning |
| --- | --- | --- | --- |
| `0` | `4` | `uint32` BE | Monotonically increasing sequence number `seq` |
| `4` | `1` | `uint8` | Channel tag (`0` = `mic` / `"You"`, `1` = `tab` / `"Others"`) |
| `5` | `N` | `int16[]` LE | Raw 16 kHz mono PCM16 samples |

## Client -> Server JSON Messages

- `{"type":"auth","protocol_version":"1","token":"<access_jwt>"}`
- `{"type":"start","protocol_version":"1","meeting_id":"<uuid>","consent_notice_version":"2026-01","last_seq":0}`
- `{"type":"refresh","protocol_version":"1","token":"<new_access_jwt>"}`
- `{"type":"ack","protocol_version":"1","last_seq":42}`
- `{"type":"question","protocol_version":"1","text":"What did we decide?"}`
- `{"type":"stop","protocol_version":"1"}`

## Server -> Client JSON Messages

- `{"type":"status","protocol_version":"1","state":"authenticated|recording|stopping|handoff_enqueued|closed","meeting_id":"...","message":"..."}`
- `{"type":"session_resumed","protocol_version":"1","meeting_id":"...","last_seq":42,"cursor_ms":12000}`
- `{"type":"caption_partial","protocol_version":"1","speaker":"You|Others","channel":"mic|tab","start_ms":0,"end_ms":2000,"text":"..."}`
- `{"type":"caption_final","protocol_version":"1","speaker":"You|Others","channel":"mic|tab","start_ms":0,"end_ms":2000,"text":"...","sequence_num":1}`
- `{"type":"item_candidate","protocol_version":"1","candidate_id":"...","item_type":"action_item|decision|open_question","text":"...","judge_score":0.82,"timestamp_start_ms":0,"timestamp_end_ms":2000,"decision_detected":true,"advisory_only":true}`
- `{"type":"qa_answer","protocol_version":"1","question":"...","answer":"...","citations":[...],"delivery":"text"}`
- `{"type":"degraded","protocol_version":"1","reason":"queue_backpressure","window_seconds":16,"queue_depth":180}`
- `{"type":"error","protocol_version":"1","code":"AUTH_FAILED|CONSENT_REQUIRED|QUOTA_EXCEEDED|CONCURRENCY_LIMIT|INVALID_FRAME|...","message":"..."}`
