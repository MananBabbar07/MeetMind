from dataclasses import dataclass
from typing import Protocol


class ChunkableSegment(Protocol):
    @property
    def id(self) -> object: ...
    @property
    def speaker_label(self) -> str: ...
    @property
    def start_ms(self) -> int: ...
    @property
    def end_ms(self) -> int: ...
    @property
    def text(self) -> str: ...


@dataclass(frozen=True, slots=True)
class EmbeddingChunk:
    content: str
    start_ms: int
    end_ms: int
    speaker_label: str | None
    first_segment_id: object | None


def _estimate_tokens(text: str) -> int:
    return max(1, len(text.split()))


def chunk_speaker_turns(
    segments: list[ChunkableSegment],
    *,
    target_tokens: int = 250,
    max_tokens: int = 400,
    overlap_segments: int = 1,
) -> list[EmbeddingChunk]:
    if not segments:
        return []

    chunks: list[EmbeddingChunk] = []
    start_idx = 0
    while start_idx < len(segments):
        window: list[ChunkableSegment] = []
        token_count = 0
        idx = start_idx
        while idx < len(segments):
            seg = segments[idx]
            seg_tokens = _estimate_tokens(seg.text)
            if window and token_count + seg_tokens > max_tokens:
                break
            window.append(seg)
            token_count += seg_tokens
            idx += 1
            if token_count >= target_tokens:
                break

        content = "\n".join(f"{s.speaker_label}: {s.text}" for s in window)
        speakers = {s.speaker_label for s in window}
        speaker_label = next(iter(speakers)) if len(speakers) == 1 else "multiple"
        chunks.append(
            EmbeddingChunk(
                content=content,
                start_ms=window[0].start_ms,
                end_ms=window[-1].end_ms,
                speaker_label=speaker_label,
                first_segment_id=window[0].id,
            )
        )
        if idx >= len(segments):
            break
        start_idx = max(start_idx + 1, idx - overlap_segments)
    return chunks
