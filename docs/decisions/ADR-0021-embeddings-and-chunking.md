# ADR-0021: Embeddings and Speaker-Turn Chunking

- **Status:** Accepted
- **Context:** Finalized meetings must be embedded into `pgvector` `embeddings` (`vector(384)`) with rich timestamp and permission metadata ready for Phase 3 RAG retrieval.
- **Options considered:**
  - *`BAAI/bge-small-en-v1.5` (384-dim) via `Embedder` Protocol + speaker-turn windowed chunking (~200-400 tokens with overlap)* — Pros: matches Phase 1 schema dimension `384` without migration, strong retrieval quality for size, fast on CPU, preserves speaker turns and exact start/end timestamps. Cons: 512-token context cap requires chunking.
  - *Hosted embedding API (e.g., OpenAI `text-embedding-3-small`)* — Pros: no local weights. Cons: dimension mismatch (1536), external egress, ongoing cost.
  - *Fixed character-count chunking* — Pros: trivial. Cons: splits mid-utterance and loses clean speaker/timestamp boundaries.
- **Decision:** Define `Embedder` Protocol in `app/embeddings/interface.py` with `SentenceTransformerEmbedder` (`BAAI/bge-small-en-v1.5`, 384-dim) and deterministic `HashEmbedder` for tests/CI. Chunk segments by speaker-turn windows targeting ~200-400 tokens with overlap, persisting `org_id`, `meeting_id`, `transcript_segment_id`, `source_type`, `source_id`, `content`, `start_ms`, `end_ms`, `speaker_label`, and `model_name`. Generate on finalization and re-embed on edit.
- **Why:** Aligns cleanly with Phase 1 schema and keeps Phase 3 permission-aware RAG grounded in exact speaker-turn timestamps.
- **Consequences:** `embeddings` gains `start_ms`, `end_ms`, and `speaker_label` metadata columns in migration `0002`.
- **Revisit-when:** Multilingual meeting corpora require a multilingual 384/768-dim embedding model.
