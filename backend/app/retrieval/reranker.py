from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    chunk_id: str
    meeting_id: str
    org_id: str
    source_type: str
    source_id: str
    content: str
    start_ms: int
    end_ms: int
    speaker_label: str | None
    vector_distance: float | None = None
    fts_rank: float | None = None
    rrf_score: float = 0.0


class Reranker(Protocol):
    async def rerank(self, query: str, chunks: list[RetrievedChunk]) -> list[RetrievedChunk]: ...


class NoOpReranker:
    async def rerank(self, query: str, chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
        _ = query
        return chunks
