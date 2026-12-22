from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.models.pipeline import Embedding
from app.embeddings.interface import Embedder
from app.retrieval.query_builder import (
    RetrievalFilter,
    build_fts_search_stmt,
    build_vector_search_stmt,
)
from app.retrieval.reranker import NoOpReranker, Reranker, RetrievedChunk


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    chunks: list[RetrievedChunk]
    debug: dict[str, object]


def reciprocal_rank_fusion(
    vector_hits: list[tuple[Embedding, float]],
    fts_hits: list[tuple[Embedding, float]],
    *,
    rrf_k: int = 60,
    top_k: int = 8,
) -> list[RetrievedChunk]:
    by_id: dict[str, RetrievedChunk] = {}
    scores: dict[str, float] = {}

    for rank, (emb, distance) in enumerate(vector_hits, start=1):
        cid = str(emb.id)
        scores[cid] = scores.get(cid, 0.0) + (1.0 / (rrf_k + rank))
        by_id[cid] = RetrievedChunk(
            chunk_id=cid,
            meeting_id=str(emb.meeting_id),
            org_id=str(emb.org_id),
            source_type=emb.source_type,
            source_id=str(emb.source_id),
            content=emb.content,
            start_ms=emb.start_ms,
            end_ms=emb.end_ms,
            speaker_label=emb.speaker_label,
            vector_distance=round(float(distance), 6),
            fts_rank=None,
            rrf_score=0.0,
        )

    for rank, (emb, fts_rank) in enumerate(fts_hits, start=1):
        cid = str(emb.id)
        scores[cid] = scores.get(cid, 0.0) + (1.0 / (rrf_k + rank))
        existing = by_id.get(cid)
        if existing is not None:
            by_id[cid] = RetrievedChunk(
                chunk_id=existing.chunk_id,
                meeting_id=existing.meeting_id,
                org_id=existing.org_id,
                source_type=existing.source_type,
                source_id=existing.source_id,
                content=existing.content,
                start_ms=existing.start_ms,
                end_ms=existing.end_ms,
                speaker_label=existing.speaker_label,
                vector_distance=existing.vector_distance,
                fts_rank=round(float(fts_rank), 6),
                rrf_score=0.0,
            )
        else:
            by_id[cid] = RetrievedChunk(
                chunk_id=cid,
                meeting_id=str(emb.meeting_id),
                org_id=str(emb.org_id),
                source_type=emb.source_type,
                source_id=str(emb.source_id),
                content=emb.content,
                start_ms=emb.start_ms,
                end_ms=emb.end_ms,
                speaker_label=emb.speaker_label,
                vector_distance=None,
                fts_rank=round(float(fts_rank), 6),
                rrf_score=0.0,
            )

    ranked_ids = sorted(scores.keys(), key=lambda key: scores[key], reverse=True)[:top_k]
    result: list[RetrievedChunk] = []
    for cid in ranked_ids:
        chunk = by_id[cid]
        result.append(
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                meeting_id=chunk.meeting_id,
                org_id=chunk.org_id,
                source_type=chunk.source_type,
                source_id=chunk.source_id,
                content=chunk.content,
                start_ms=chunk.start_ms,
                end_ms=chunk.end_ms,
                speaker_label=chunk.speaker_label,
                vector_distance=chunk.vector_distance,
                fts_rank=chunk.fts_rank,
                rrf_score=round(scores[cid], 6),
            )
        )
    return result


class RetrievalService:
    def __init__(
        self,
        session: AsyncSession,
        embedder: Embedder,
        settings: Settings,
        reranker: Reranker | None = None,
    ) -> None:
        self._session = session
        self._embedder = embedder
        self._settings = settings
        self._reranker: Reranker = reranker or NoOpReranker()

    async def search(
        self,
        query: str,
        rf: RetrievalFilter,
        *,
        top_k: int | None = None,
        max_cosine_distance: float | None = None,
    ) -> RetrievalResult:
        cleaned = query.strip()
        if not cleaned:
            return RetrievalResult(
                chunks=[], debug={"chunk_ids": [], "vector_hits": 0, "fts_hits": 0}
            )

        resolved_top_k = top_k or self._settings.retrieval_top_k
        resolved_cutoff = (
            max_cosine_distance
            if max_cosine_distance is not None
            else self._settings.retrieval_max_cosine_distance
        )
        query_vector = self._embedder.embed([cleaned])[0]

        vec_stmt = build_vector_search_stmt(
            rf,
            query_vector,
            limit=self._settings.retrieval_vector_top_k,
            max_cosine_distance=resolved_cutoff,
        )
        fts_stmt = build_fts_search_stmt(
            rf,
            cleaned,
            limit=self._settings.retrieval_fts_top_k,
        )
        vec_rows = [
            (row[0], float(row[1])) for row in (await self._session.execute(vec_stmt)).all()
        ]
        fts_rows = [
            (row[0], float(row[1])) for row in (await self._session.execute(fts_stmt)).all()
        ]

        fused = reciprocal_rank_fusion(
            vec_rows,
            fts_rows,
            rrf_k=self._settings.retrieval_rrf_k,
            top_k=resolved_top_k,
        )
        reranked = await self._reranker.rerank(cleaned, fused)

        debug: dict[str, object] = {
            "chunk_ids": [c.chunk_id for c in reranked],
            "vector_hits": len(vec_rows),
            "fts_hits": len(fts_rows),
            "cosine_cutoff": resolved_cutoff,
            "scores": [
                {
                    "chunk_id": c.chunk_id,
                    "vector_distance": c.vector_distance,
                    "fts_rank": c.fts_rank,
                    "rrf_score": c.rrf_score,
                }
                for c in reranked
            ],
        }
        return RetrievalResult(chunks=reranked, debug=debug)
