# ADR-0031: Hybrid Retrieval with RRF and SQL Permission Filtering

- **Status:** Accepted
- **Context:** Meeting Q&A needs both semantic recall (paraphrased concepts) and exact lexical recall (names, IDs, dates), while strictly preventing cross-org, cross-permission, draft, or quarantined content leakage.
- **Options considered:**
  - *pgvector cosine top 30 + Postgres stored `tsvector` GIN full-text top 30, SQL-filtered before ranking, fused with RRF (`k=60`), final `top_k=8`, cosine distance cutoff `0.55`, no-op `Reranker` Protocol* — Pros: zero extra infra, atomic SQL permission enforcement before scoring, deterministic lexical + semantic fusion, clean upgrade hook for cross-encoder reranking later. Cons: `tsvector` English stemming defaults require tuning for multilingual orgs.
  - *Vector search only with post-filtering in Python* — Pros: fewer SQL lines. Cons: leaks pool capacity and risks accidental permission-filter bugs or zero-result truncation.
- **Decision:** Add persisted generated column `embeddings.search_vector` (`tsvector`) with GIN index in migration `0003`. Centralize all access filtering inside `app/retrieval/query_builder.py` so every retrieval query applies org, role, meeting-grant, finalized/draft, quarantine, and purged checks **in SQL prior to ranking**. Fuse ranks with RRF and apply `NoOpReranker` behind `Reranker` Protocol.
- **Why:** Defense-in-depth security (impossible to score unauthorized chunks) combined with proven hybrid retrieval quality.
- **Consequences:** All parameters (`RETRIEVAL_TOP_K`, `RETRIEVAL_VECTOR_TOP_K`, `RETRIEVAL_FTS_TOP_K`, `RETRIEVAL_RRF_K`, `RETRIEVAL_MAX_COSINE_DISTANCE`) are tunable via environment variables and evaluated via `evals/`.
- **Revisit-when:** Real multi-meeting evals show cross-encoder reranking meaningfully improves `MRR`/`recall@8`.
