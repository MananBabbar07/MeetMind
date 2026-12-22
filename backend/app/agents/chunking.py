from collections.abc import Callable
from dataclasses import dataclass

from app.guardrails.injection import wrap_untrusted_transcript


@dataclass(frozen=True, slots=True)
class AgentSegment:
    segment_id: str
    speaker_label: str
    start_ms: int
    end_ms: int
    text: str


def format_segments_block(segments: list[AgentSegment]) -> str:
    lines = [
        (
            f"[seg={seg.segment_id} start={seg.start_ms} end={seg.end_ms} "
            f"speaker={seg.speaker_label}] {seg.text}"
        )
        for seg in segments
    ]
    return wrap_untrusted_transcript("\n".join(lines))


def chunk_agent_segments(
    segments: list[AgentSegment],
    *,
    max_tokens: int = 800,
    overlap_segments: int = 2,
) -> list[list[AgentSegment]]:
    if not segments:
        return []
    chunks: list[list[AgentSegment]] = []
    start = 0
    while start < len(segments):
        window: list[AgentSegment] = []
        tokens = 0
        idx = start
        while idx < len(segments):
            seg = segments[idx]
            seg_tokens = max(1, len(seg.text.split()))
            if window and tokens + seg_tokens > max_tokens:
                break
            window.append(seg)
            tokens += seg_tokens
            idx += 1
        chunks.append(window)
        if idx >= len(segments):
            break
        start = max(start + 1, idx - overlap_segments)
    return chunks


def normalize_for_dedup(text: str) -> set[str]:
    return {tok.strip(".,!?;:\"'()[]{}").lower() for tok in text.split() if len(tok) > 2}


def jaccard_similarity(left: str, right: str) -> float:
    a = normalize_for_dedup(left)
    b = normalize_for_dedup(right)
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def deduplicate_texts[T](
    items: list[T],
    key_fn: Callable[[T], str],
    similarity_threshold: float = 0.8,
) -> list[T]:
    kept: list[T] = []
    for candidate in items:
        cand_text = key_fn(candidate)
        duplicate = any(
            jaccard_similarity(cand_text, key_fn(existing)) >= similarity_threshold
            for existing in kept
        )
        if not duplicate:
            kept.append(candidate)
    return kept
