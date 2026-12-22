# Architecture

## System Components

```mermaid
flowchart TB
    subgraph ClientLayer["Clients"]
        Web["Web / Desktop Client (Phase 3-4)"]
        CLI["API / Admin Client"]
    end

    subgraph Runtime["Docker Compose Local Runtime"]
        API["FastAPI Backend (:8000)"]
        Worker["Celery Worker (-Q default)"]
        WorkerML["Celery ML Worker (-Q ml, concurrency=1, profile=ml)"]
        PG[("PostgreSQL 16 + pgvector")]
        Redis[("Redis 7")]
        S3[("MinIO / S3 Object Storage")]
    end

    subgraph AI["AI & Guardrails (Phase 2)"]
        LLM["LLMProvider (Fake / Ollama / OpenAI-compat)"]
        JudgeLLM["Judge LLM (JUDGE_LLM_*)"]
        STT["faster-whisper + pyannote + ffmpeg"]
        Guard["Presidio / Regex PII + Injection Quarantine"]
        Emb["Embedder (bge-small-en-v1.5 / HashEmbedder)"]
    end

    Web --> API
    CLI --> API
    API --> PG
    API --> Redis
    API --> S3
    API -->|default queue| Redis
    API -->|ml queue| Redis
    Redis --> Worker
    Redis --> WorkerML
    Worker --> PG
    Worker --> Redis
    WorkerML --> PG
    WorkerML --> S3
    WorkerML --> STT
    WorkerML --> Guard
    WorkerML --> LLM
    WorkerML --> JudgeLLM
    WorkerML --> Emb
```

## Phase 2 Batch Pipeline Flow

```mermaid
flowchart TD
    Upload["POST /meetings/{id}/upload"] --> Validate["Magic-byte, extension, size & duration check"]
    Validate --> Quota["Atomic Redis Lua quota reserve (minutes + storage + req)"]
    Quota --> Store["Storage.put_bytes (original.{ext})"]
    Store --> Enq["Enqueue run_meeting_pipeline -> ml queue"]
    Enq --> S1["normalize (ffmpeg -> 16 kHz mono WAV)"]
    S1 --> S2["transcribe (faster-whisper + VAD + word timestamps)"]
    S2 --> S3["diarize (pyannote 3.1 or Speaker fallback) + max-overlap align"]
    S3 --> S4["guardrails (injection quarantine + reversible PII vault)"]
    S4 --> S5["agents (summarizer, action_item, decision, open_question, sentiment)"]
    S5 --> S6["reviewer (supported / partially_supported / unsupported)"]
    S6 --> S7["judge (faithfulness, specificity, completeness -> needs_review)"]
    S7 --> S8["awaiting_approval"]
    S8 --> Review["Human approve / edit (ItemRevision) / reject -> HumanLabel"]
    Review --> Final["POST /finalize -> EmbeddingService -> pgvector embeddings"]
```

## Request & Authorization Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant MW as RequestContextMiddleware
    participant DEP as Auth & Authz Dependencies
    participant SVC as Domain Service
    participant R as Redis
    participant DB as PostgreSQL

    C->>MW: HTTP request (optional X-Request-ID)
    MW->>DEP: bind request_id to structlog contextvars
    DEP->>R: check revoked:access:{jti}
    DEP->>DB: load User, Membership, Meeting, Grant
    DEP->>DEP: evaluate central RBAC / meeting policy
    alt Denied
        DEP-->>C: 401/403 uniform error envelope
    else Allowed
        DEP->>SVC: pass typed OrgAccessContext / MeetingAccessContext
        SVC->>R: atomic Lua quota reserve
        SVC->>DB: domain write + audit_log append
        SVC-->>C: response + X-Request-ID
    end
```

## Atomic Quota Reserve & Flush Flow

```mermaid
flowchart LR
    Req["API / Upload Request"] --> LuaRes["Atomic Lua _RESERVE_SCRIPT (base + pending + delta <= limit)"]
    LuaRes -->|exceeded| E429["HTTP 429 QUOTA_EXCEEDED"]
    LuaRes -->|allowed| Hot["HINCRBY usage:{org}:{date} + SADD usage:dirty"]
    Beat["Celery Worker / POST /usage/flush"] --> LuaDrain["Atomic Lua _DRAIN_HASH_SCRIPT (INCRBY base + DEL + SREM)"]
    LuaDrain --> Upsert["Postgres INSERT ... ON CONFLICT DO UPDATE org_usage"]
```

## Backend Module Boundaries

| Package | Responsibility |
| --- | --- |
| `app/config.py`, `app/logging.py`, `app/errors.py`, `app/middleware.py` | Runtime config, JSON logging, uniform error envelopes, request IDs |
| `app/db/` | Async SQLAlchemy engine/session, `Base`, ORM models (migrations `0001`-`0002`) |
| `app/cache/` | Typed async Redis client helpers (no `# type: ignore`) |
| `app/security/` | Argon2id hashing, JWT mint/decode, Redis revocation & Lua refresh rotation |
| `app/authz/` | Single-source RBAC matrix, layered meeting policies, FastAPI authz deps |
| `app/storage/` | `Storage` Protocol, `S3Storage` (MinIO/S3), `LocalStorage`, magic-byte validation |
| `app/llm/` | `LLMProvider` Protocol, `OpenAICompatibleProvider`, `OllamaProvider`, `FakeLLMProvider` |
| `app/guardrails/` | Presidio/regex reversible PII redactor, injection detector/quarantine, citation validator |
| `app/agents/` | Versioned prompts (`prompts/*`), map-reduce chunking/dedup, 5 extractors, reviewer, judge |
| `app/pipeline/` | State machine, normalizer, transcriber, diarizer + word aligner, resumable orchestrator |
| `app/embeddings/` | `Embedder` Protocol (`bge-small-en-v1.5` / `HashEmbedder`), speaker-turn chunker, service |
| `app/metrics/` | Cohen's kappa calculation |
| `app/services/` | Domain logic (`auth`, `orgs`, `meetings`, `audit`, `quotas`, `review`) |
| `app/api/` | Thin FastAPI routers using authz deps exclusively |
| `app/worker/` | Celery app with `default` and `ml` queues |
| `app/scripts/` | `seed.py`, `kappa.py`, `demo.py` |

## Redis DB Partitioning

- DB `0`: Access-token revocation, refresh-token families, atomic quota bases & pending hashes
- DB `1`: Isolated integration test Redis (`TEST_REDIS_URL`)
- DB `2`: Celery broker (`default` and `ml` queues)
- DB `3`: Celery result backend


## Phase 3 RAG & Voice Q&A Architecture

```mermaid
flowchart TB
    Browser["Next.js Web App (:3000)"] -->|BFF /api/auth + /api/backend| API["FastAPI Backend (:8000)"]
    API -->|POST /qa/ask/voice| Voice["Voice Service (profile=ml, X-Internal-Token)"]
    Voice -->|faster-whisper STT| API
    API --> Query["SQL Permission Filter (query_builder.py)"]
    Query --> Vec["pgvector Cosine Top 30"]
    Query --> FTS["tsvector GIN Top 30"]
    Vec --> RRF["RRF Fusion -> NoOpReranker -> Top 8"]
    FTS --> RRF
    RRF --> PII["PIIRedactor + untrusted_transcript"]
    PII --> LLM["LLMProvider (structured citations)"]
    LLM -->|delivery=speech| TTS["Voice Service (Piper TTS) -> Storage TTL cache"]
    LLM --> DB[("qa_sessions / qa_messages / qa_message_meetings")]
```


## Phase 4 Live Pipeline Architecture

```mermaid
flowchart LR
    Browser["/live (getDisplayMedia + Mic + AudioWorklet)"] -->|WS binary PCM16| GW["FastAPI LiveGateway"]
    GW --> Redis["Redis State (TTL 600s) + Concurrency Slots"]
    GW --> Voice["voice /live/transcribe-window (base int8 + VAD)"]
    GW --> Draft["Transcript (kind=live, is_superseded)"]
    GW --> LiveAgents["Existing guardrails + agents + judge (advisory only)"]
    GW -->|stop| WAV["Assemble WAV -> Storage"]
    WAV --> Batch["Phase 2 Batch Pipeline (supersedes live_draft)"]
```
