# Hybrid Retrieval & RAG

## Architecture

```mermaid
flowchart LR
    Q["User Question (text or STT)"] --> Filter["SQL Permission Filter (query_builder.py)"]
    Filter --> Vec["pgvector Cosine Top 30 (<= 0.55)"]
    Filter --> FTS["Postgres tsvector GIN Top 30"]
    Vec --> RRF["Reciprocal Rank Fusion (k=60)"]
    FTS --> RRF
    RRF --> Rerank["Reranker Protocol (NoOpReranker)"]
    Rerank --> TopK["Top 8 Chunks"]
    TopK --> PII["PIIRedactor + untrusted_transcript wrapper"]
    PII --> LLM["LLMProvider (structured citations)"]
    LLM --> Check{"All citations in retrieved set?"}
    Check -->|No, retry once| LLM
    Check -->|Still no / empty| NotFound["Not found in your meetings."]
    Check -->|Yes| Resp["De-redact (if authorized) + persist qa_messages"]
```

## Single Source Permission Filter (`app/retrieval/query_builder.py`)

Applied **in SQL before ranking**:
- `embeddings.org_id == org_id` AND `meetings.org_id == org_id`
- `meetings.transcript_purged = false`
- `meetings.status != 'failed'`
- `COALESCE(transcript_segments.is_quarantined, false) = false`
- Org `owner`/`admin` (`meeting:admin_all`) see all org meetings; `member`/`guest` require an explicit `meeting_permissions` row
- Drafts (`awaiting_approval`) excluded unless `include_drafts=true` AND caller has `editor+` (never `guest` or `viewer`)
- Optional filters: `meeting_ids`, `date_from`, `date_to`, `speaker`, `source_types`

## Fusion & Parameters

| Parameter (env) | Default | Purpose |
| --- | --- | --- |
| `RETRIEVAL_VECTOR_TOP_K` | `30` | Vector candidate pool |
| `RETRIEVAL_FTS_TOP_K` | `30` | Full-text candidate pool |
| `RETRIEVAL_RRF_K` | `60` | RRF smoothing constant (`1 / (k + rank)`) |
| `RETRIEVAL_TOP_K` | `8` | Final chunk limit passed to LLM |
| `RETRIEVAL_MAX_COSINE_DISTANCE` | `0.55` | Distance cutoff rejecting unrelated queries |

## Synthetic Evaluation Tuning Results

- Corpus: `evals/data/synthetic/retrieval.json` (6 chunks across 2 orgs, private, draft, quarantined; 4 queries incl. 2 adversarial permission-negative cases)
- `recall@8`: `1.0`
- `MRR`: `1.0`
- `citation_validity_rate`: `1.0`
- `answer_faithfulness`: `0.9`
- `permission_leak_rate`: `0.0` (hard CI gate: must remain exactly `0.0`)
