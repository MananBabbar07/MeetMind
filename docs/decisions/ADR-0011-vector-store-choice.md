# ADR-0011: Vector Store Choice (pgvector)

- **Status:** Accepted
- **Context:** Phase 3 RAG requires cosine similarity search over meeting transcript segments and extracted items with strict multi-tenant org and meeting-level permission filtering.
- **Options considered:**
  - *PostgreSQL + `pgvector` (`vector(384)`, HNSW cosine index)* — Pros: single source of truth, ACID consistency when meetings are deleted (`ON DELETE CASCADE`), exact SQL joins against `meeting_permissions`, zero extra database to operate locally. Cons: lower ceiling than specialized distributed vector clusters at tens of millions of vectors.
  - *Dedicated vector DB (Qdrant / Milvus / Weaviate)* — Pros: advanced ANN tuning and sharding at massive scale. Cons: dual-write consistency bugs, harder transactional permission filtering, extra container overhead.
- **Decision:** Use `pgvector` inside the existing PostgreSQL 16 instance (`pgvector/pgvector:pg16`) with an `embeddings` table holding `Vector(384)`, `org_id`, `meeting_id`, and an HNSW `vector_cosine_ops` index.
- **Why:** Keeps local Compose simple and makes permission-aware RAG joins trivially correct and atomic.
- **Consequences:** Embedding dimension `384` targets compact local models (`BAAI/bge-small-en-v1.5`, `all-MiniLM-L6-v2`); switching to a larger embedding model requires an explicit migration altering the column and rebuilding the HNSW index.
- **Revisit-when:** Vector count exceeds several million rows or p99 retrieval latency misses SLA after HNSW tuning.
