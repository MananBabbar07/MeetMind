import math
from dataclasses import dataclass

import jiwer

from app.embeddings.interface import Embedder
from app.metrics.kappa import KappaResult, cohens_kappa


@dataclass(frozen=True, slots=True)
class PredictedEvalItem:
    text: str
    timestamp_start_ms: int
    timestamp_end_ms: int


@dataclass(frozen=True, slots=True)
class ExpectedEvalItem:
    text: str
    timestamp_start_ms: int
    timestamp_end_ms: int


@dataclass(frozen=True, slots=True)
class MatchScores:
    precision: float
    recall: float
    f1: float
    matched: int
    predicted: int
    expected: int


def compute_wer(references: list[str], hypotheses: list[str]) -> float:
    if not references or not hypotheses:
        return 0.0
    score: float = float(jiwer.wer(references, hypotheses))
    return round(score, 4)


def cosine_similarity(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    norm_l = math.sqrt(sum(a * a for a in left))
    norm_r = math.sqrt(sum(b * b for b in right))
    if norm_l == 0.0 or norm_r == 0.0:
        return 0.0
    return dot / (norm_l * norm_r)


def timestamp_overlap_ratio(start_a: int, end_a: int, start_b: int, end_b: int) -> float:
    inter = max(0, min(end_a, end_b) - max(start_a, start_b))
    union = max(end_a, end_b) - min(start_a, start_b)
    if union <= 0:
        return 0.0
    return inter / union


def match_items(
    predicted: list[PredictedEvalItem],
    expected: list[ExpectedEvalItem],
    embedder: Embedder,
    *,
    min_similarity: float = 0.45,
    min_time_overlap: float = 0.25,
) -> MatchScores:
    if not predicted and not expected:
        return MatchScores(precision=1.0, recall=1.0, f1=1.0, matched=0, predicted=0, expected=0)
    if not predicted or not expected:
        return MatchScores(
            precision=0.0,
            recall=0.0,
            f1=0.0,
            matched=0,
            predicted=len(predicted),
            expected=len(expected),
        )

    pred_vecs = embedder.embed([p.text for p in predicted])
    exp_vecs = embedder.embed([e.text for e in expected])
    used_expected: set[int] = set()
    matched = 0

    for p_idx, pred in enumerate(predicted):
        best_idx = -1
        best_score = -1.0
        for e_idx, exp in enumerate(expected):
            if e_idx in used_expected:
                continue
            sim = cosine_similarity(pred_vecs[p_idx], exp_vecs[e_idx])
            overlap = timestamp_overlap_ratio(
                pred.timestamp_start_ms,
                pred.timestamp_end_ms,
                exp.timestamp_start_ms,
                exp.timestamp_end_ms,
            )
            if sim >= min_similarity and overlap >= min_time_overlap and sim > best_score:
                best_score = sim
                best_idx = e_idx
        if best_idx != -1:
            used_expected.add(best_idx)
            matched += 1

    precision = matched / len(predicted)
    recall = matched / len(expected)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return MatchScores(
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        matched=matched,
        predicted=len(predicted),
        expected=len(expected),
    )


def compute_judge_agreement(pairs: list[tuple[str, str]]) -> KappaResult:
    return cohens_kappa(pairs)
