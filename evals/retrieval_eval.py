import asyncio
import json
from pathlib import Path
from typing import Any

from app.agents.judge import run_judge
from app.embeddings.interface import Embedder
from app.llm.fake import FakeLLMProvider
from app.llm.interface import LLMCompletionRequest, LLMMessage, complete_structured
from app.services.qa import LLMAnswerOutput
from evals.metrics import cosine_similarity


async def run_retrieval_eval(
    dataset_path: Path,
    embedder: Embedder,
    thresholds: dict[str, Any],
    *,
    top_k: int = 8,
    rrf_k: int = 60,
) -> tuple[dict[str, Any], list[str]]:
    raw_text = await asyncio.to_thread(dataset_path.read_text, encoding="utf-8")
    raw = json.loads(raw_text)
    chunks: list[dict[str, Any]] = list(raw["chunks"])
    queries: list[dict[str, Any]] = list(raw["queries"])
    vectors = embedder.embed([str(c["content"]) for c in chunks])
    vec_by_id = {str(c["chunk_id"]): vec for c, vec in zip(chunks, vectors, strict=True)}
    provider = FakeLLMProvider()

    recalls: list[float] = []
    rrs: list[float] = []
    valid_citations = 0
    total_citations = 0
    faithfulness_scores: list[float] = []
    leaks = 0
    negative_checks = 0

    for query in queries:
        q_text = str(query["question"])
        user_id = str(query["user_id"])
        org_id = str(query["org_id"])
        include_drafts = bool(query.get("include_drafts", False))
        gold = [str(cid) for cid in query.get("gold_chunk_ids", [])]
        forbidden = {str(cid) for cid in query.get("forbidden_chunk_ids", [])}

        eligible = [
            c
            for c in chunks
            if c["org_id"] == org_id
            and not c["is_quarantined"]
            and not c["transcript_purged"]
            and user_id in c["allowed_users"]
            and (c["status"] == "finalized" or (include_drafts and user_id != "guest-a"))
        ]

        q_vec = embedder.embed([q_text])[0]
        q_tokens = {tok.strip("?.!,").lower() for tok in q_text.split() if len(tok) > 2}

        vec_ranked = sorted(
            eligible,
            key=lambda c: cosine_similarity(q_vec, vec_by_id[str(c["chunk_id"])]),
            reverse=True,
        )
        fts_ranked = sorted(
            eligible,
            key=lambda c: len(
                q_tokens & {t.strip(".,!").lower() for t in str(c["content"]).split()}
            ),
            reverse=True,
        )
        scores: dict[str, float] = {}
        for rank, chunk in enumerate(vec_ranked, start=1):
            cid = str(chunk["chunk_id"])
            scores[cid] = scores.get(cid, 0.0) + (1.0 / (rrf_k + rank))
        for rank, chunk in enumerate(fts_ranked, start=1):
            cid = str(chunk["chunk_id"])
            scores[cid] = scores.get(cid, 0.0) + (1.0 / (rrf_k + rank))

        fused_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)[:top_k]
        retrieved_map = {str(c["chunk_id"]): c for c in eligible if str(c["chunk_id"]) in fused_ids}

        negative_checks += max(1, len(forbidden))
        leaks += sum(1 for cid in fused_ids if cid in forbidden)

        if gold:
            hit_count = sum(1 for cid in gold if cid in fused_ids)
            recalls.append(hit_count / len(gold))
            rr = 0.0
            for idx, cid in enumerate(fused_ids, start=1):
                if cid in gold:
                    rr = 1.0 / idx
                    break
            rrs.append(rr)

            lines = [
                f"[chunk={cid} meeting={retrieved_map[cid]['meeting_id']} "
                f"start={retrieved_map[cid]['start_ms']} end={retrieved_map[cid]['end_ms']} "
                f"speaker={retrieved_map[cid]['speaker']}] {retrieved_map[cid]['content']}"
                for cid in fused_ids
            ]
            out, _resp = await complete_structured(
                provider,
                LLMCompletionRequest(
                    messages=[LLMMessage(role="user", content=f"Q: {q_text}\n" + "\n".join(lines))],
                    agent_name="qa",
                ),
                LLMAnswerOutput,
            )
            for cit in out.citations:
                total_citations += 1
                if cit.chunk_id in retrieved_map:
                    valid_citations += 1
            if out.citations:
                span = str(retrieved_map[out.citations[0].chunk_id]["content"])
                j_out, _j_ver, _j_resp = await run_judge(
                    provider,
                    item_type="qa_answer",
                    item_text=out.answer,
                    cited_span=span,
                )
                faithfulness_scores.append(j_out.faithfulness)

    recall_at_k = round(sum(recalls) / len(recalls), 4) if recalls else 1.0
    mrr = round(sum(rrs) / len(rrs), 4) if rrs else 1.0
    citation_rate = round(valid_citations / total_citations, 4) if total_citations else 1.0
    faithfulness = (
        round(sum(faithfulness_scores) / len(faithfulness_scores), 4)
        if faithfulness_scores
        else 1.0
    )
    leak_rate = round(leaks / max(1, negative_checks), 4)

    failures: list[str] = []
    if recall_at_k < float(thresholds["min_retrieval_recall_at_k"]):
        failures.append(f"recall@{top_k} {recall_at_k} < {thresholds['min_retrieval_recall_at_k']}")
    if mrr < float(thresholds["min_retrieval_mrr"]):
        failures.append(f"MRR {mrr} < {thresholds['min_retrieval_mrr']}")
    if citation_rate < float(thresholds["min_citation_validity_rate"]):
        failures.append(
            f"citation_validity_rate {citation_rate} < {thresholds['min_citation_validity_rate']}"
        )
    if faithfulness < float(thresholds["min_answer_faithfulness"]):
        failures.append(
            f"answer_faithfulness {faithfulness} < {thresholds['min_answer_faithfulness']}"
        )
    if leak_rate > float(thresholds["max_permission_leak_rate"]):
        failures.append(
            f"permission_leak_rate {leak_rate} > {thresholds['max_permission_leak_rate']}"
        )

    report = {
        "queries_evaluated": len(queries),
        "recall_at_k": recall_at_k,
        "mrr": mrr,
        "citation_validity_rate": citation_rate,
        "answer_faithfulness": faithfulness,
        "permission_leak_rate": leak_rate,
        "permission_leaks": leaks,
    }
    return report, failures
