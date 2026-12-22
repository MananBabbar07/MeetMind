import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from app.agents.action_items import run_action_items_agent
from app.agents.chunking import AgentSegment
from app.agents.decisions import run_decisions_agent
from app.agents.judge import run_judge
from app.embeddings.hash_embedder import HashEmbedder
from app.embeddings.interface import Embedder
from app.embeddings.sentence_transformer import SentenceTransformerEmbedder
from app.llm.fake import FakeLLMProvider
from evals.dataset import load_dataset
from evals.live_eval import evaluate_live
from evals.metrics import (
    ExpectedEvalItem,
    PredictedEvalItem,
    compute_judge_agreement,
    compute_wer,
    match_items,
)
from evals.retrieval_eval import run_retrieval_eval

DEFAULT_DATASET = Path("/evals/data/synthetic/meetings.json")
DEFAULT_RETRIEVAL_DATASET = Path("/evals/data/synthetic/retrieval.json")
DEFAULT_THRESHOLDS = Path("/evals/thresholds.json")


def _resolve_path(candidate: Path, fallback_relative: str) -> Path:
    if candidate.exists():
        return candidate
    return Path(__file__).resolve().parent / fallback_relative


async def run_eval(mode: str, dataset_path: Path, thresholds_path: Path) -> dict[str, Any]:
    dataset = load_dataset(dataset_path)
    thresholds_text = await asyncio.to_thread(thresholds_path.read_text, encoding="utf-8")
    thresholds = json.loads(thresholds_text)
    matching = thresholds.get("matching", {})
    min_sim = float(matching.get("min_similarity", 0.45))
    min_overlap = float(matching.get("min_time_overlap", 0.25))

    provider = FakeLLMProvider()
    embedder: Embedder = (
        SentenceTransformerEmbedder() if mode == "ml" else HashEmbedder(dimension=384)
    )

    refs: list[str] = []
    hyps: list[str] = []
    all_pred_actions: list[PredictedEvalItem] = []
    all_exp_actions: list[ExpectedEvalItem] = []
    all_pred_decisions: list[PredictedEvalItem] = []
    all_exp_decisions: list[ExpectedEvalItem] = []
    judge_pairs: list[tuple[str, str]] = []
    judge_hits = 0

    for meeting in dataset.meetings:
        refs.append(meeting.reference_transcript)
        hyps.append(meeting.hypothesis_transcript)
        segments = [
            AgentSegment(
                segment_id=seg.segment_id,
                speaker_label=seg.speaker_label,
                start_ms=seg.start_ms,
                end_ms=seg.end_ms,
                text=seg.text,
            )
            for seg in meeting.segments
        ]
        actions, _a_rej, _a_ver, _a_resp = await run_action_items_agent(
            provider, segments, meeting.duration_ms
        )
        decisions, _d_rej, _d_ver, _d_resp = await run_decisions_agent(
            provider, segments, meeting.duration_ms
        )
        all_pred_actions.extend(
            PredictedEvalItem(
                text=item.text,
                timestamp_start_ms=item.timestamp_start_ms,
                timestamp_end_ms=item.timestamp_end_ms,
            )
            for item in actions
        )
        all_exp_actions.extend(
            ExpectedEvalItem(
                text=item.text,
                timestamp_start_ms=item.timestamp_start_ms,
                timestamp_end_ms=item.timestamp_end_ms,
            )
            for item in meeting.expected_action_items
        )
        all_pred_decisions.extend(
            PredictedEvalItem(
                text=item.text,
                timestamp_start_ms=item.timestamp_start_ms,
                timestamp_end_ms=item.timestamp_end_ms,
            )
            for item in decisions
        )
        all_exp_decisions.extend(
            ExpectedEvalItem(
                text=item.text,
                timestamp_start_ms=item.timestamp_start_ms,
                timestamp_end_ms=item.timestamp_end_ms,
            )
            for item in meeting.expected_decisions
        )
        for case in meeting.judge_cases:
            out, _j_ver, _j_resp = await run_judge(
                provider,
                item_type=case.item_type,
                item_text=case.item_text,
                cited_span=case.cited_span,
            )
            verdict = "positive" if out.composite_score >= 0.7 else "negative"
            judge_pairs.append((verdict, case.human_label))
            if verdict == case.human_label:
                judge_hits += 1

    wer = compute_wer(refs, hyps)
    action_scores = match_items(
        all_pred_actions,
        all_exp_actions,
        embedder,
        min_similarity=min_sim,
        min_time_overlap=min_overlap,
    )
    decision_scores = match_items(
        all_pred_decisions,
        all_exp_decisions,
        embedder,
        min_similarity=min_sim,
        min_time_overlap=min_overlap,
    )
    kappa = compute_judge_agreement(judge_pairs)
    agreement = round(judge_hits / len(judge_pairs), 4) if judge_pairs else 0.0

    failures: list[str] = []
    if wer > float(thresholds["max_wer"]):
        failures.append(f"WER {wer} > {thresholds['max_wer']}")
    if action_scores.f1 < float(thresholds["min_action_item_f1"]):
        failures.append(f"action_item F1 {action_scores.f1} < {thresholds['min_action_item_f1']}")
    if decision_scores.f1 < float(thresholds["min_decision_f1"]):
        failures.append(f"decision F1 {decision_scores.f1} < {thresholds['min_decision_f1']}")
    if agreement < float(thresholds["min_judge_agreement"]):
        failures.append(f"judge agreement {agreement} < {thresholds['min_judge_agreement']}")

    retrieval_path = _resolve_path(DEFAULT_RETRIEVAL_DATASET, "data/synthetic/retrieval.json")
    retrieval_report, retrieval_failures = await run_retrieval_eval(
        retrieval_path,
        embedder,
        thresholds,
    )
    failures.extend(retrieval_failures)

    live_report = await evaluate_live(dataset_path)
    live_limits = thresholds.get("live", {})
    if live_limits:
        if live_report["caption_latency_p95_ms"] > float(live_limits["max_caption_latency_p95_ms"]):
            failures.append(
                f"live caption p95 {live_report['caption_latency_p95_ms']}ms > "
                f"{live_limits['max_caption_latency_p95_ms']}ms"
            )
        if live_report["live_vs_batch_wer_delta"] > float(
            live_limits["max_live_vs_batch_wer_delta"]
        ):
            failures.append(
                f"live vs batch WER delta {live_report['live_vs_batch_wer_delta']} > "
                f"{live_limits['max_live_vs_batch_wer_delta']}"
            )
        if live_report["live_item_precision"] < float(live_limits["min_live_item_precision"]):
            failures.append(
                f"live item precision {live_report['live_item_precision']} < "
                f"{live_limits['min_live_item_precision']}"
            )
        if live_report["resume_correctness_rate"] < float(
            live_limits["min_resume_correctness_rate"]
        ):
            failures.append(
                f"live resume rate {live_report['resume_correctness_rate']} < "
                f"{live_limits['min_resume_correctness_rate']}"
            )

    return {
        "mode": mode,
        "dataset_version": dataset.version,
        "meetings_evaluated": len(dataset.meetings),
        "wer": wer,
        "action_items": {
            "precision": action_scores.precision,
            "recall": action_scores.recall,
            "f1": action_scores.f1,
            "matched": action_scores.matched,
            "predicted": action_scores.predicted,
            "expected": action_scores.expected,
        },
        "decisions": {
            "precision": decision_scores.precision,
            "recall": decision_scores.recall,
            "f1": decision_scores.f1,
            "matched": decision_scores.matched,
            "predicted": decision_scores.predicted,
            "expected": decision_scores.expected,
        },
        "judge": {
            "agreement": agreement,
            "kappa": kappa.kappa,
            "kappa_reason": kappa.reason,
            "samples": len(judge_pairs),
        },
        "retrieval": retrieval_report,
        "live": live_report,
        "passed": len(failures) == 0,
        "failures": failures,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["ci", "ml"], default="ci")
    parser.add_argument("--dataset", default=str(DEFAULT_DATASET))
    parser.add_argument("--thresholds", default=str(DEFAULT_THRESHOLDS))
    parser.add_argument("--output", default="")
    args = parser.parse_args()

    dataset_path = _resolve_path(Path(args.dataset), "data/synthetic/meetings.json")
    thresholds_path = _resolve_path(Path(args.thresholds), "thresholds.json")
    report = asyncio.run(run_eval(args.mode, dataset_path, thresholds_path))
    rendered = json.dumps(report, indent=2)
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    print(rendered)
    if not report["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
