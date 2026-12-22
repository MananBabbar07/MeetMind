from dataclasses import dataclass

from app.live.transcriber import LiveTranscriptWindow


@dataclass(frozen=True)
class StabilizedUpdate:
    final_text: str | None
    partial_text: str | None


class StablePrefixFinalizer:
    def __init__(self, *, min_stable_hits: int = 1) -> None:
        self._min_stable_hits = min_stable_hits
        self._prev_tokens: list[str] = []
        self._committed_count = 0
        self._pending_prefix: list[str] = []
        self._stable_hits = 0

    def push(self, window: LiveTranscriptWindow) -> StabilizedUpdate:
        if not window.has_speech or not window.text.strip():
            return StabilizedUpdate(final_text=None, partial_text=None)
        tokens = window.text.strip().split()
        if not tokens:
            return StabilizedUpdate(final_text=None, partial_text=None)

        if not self._prev_tokens:
            self._prev_tokens = tokens
            return StabilizedUpdate(final_text=None, partial_text=" ".join(tokens))

        prefix_len = 0
        for a, b in zip(self._prev_tokens, tokens, strict=False):
            if a.lower() == b.lower():
                prefix_len += 1
            else:
                break

        if prefix_len == 0:
            flushed = " ".join(self._prev_tokens)
            self._prev_tokens = tokens
            self._committed_count = 0
            self._pending_prefix = []
            self._stable_hits = 0
            return StabilizedUpdate(final_text=flushed, partial_text=" ".join(tokens))

        candidate = tokens[:prefix_len]
        if candidate == self._pending_prefix:
            self._stable_hits += 1
        else:
            self._pending_prefix = candidate
            self._stable_hits = 1

        final_text: str | None = None
        if self._stable_hits >= self._min_stable_hits and prefix_len > self._committed_count:
            final_text = " ".join(tokens[self._committed_count : prefix_len])
            self._committed_count = prefix_len

        tail = tokens[self._committed_count :]
        partial_text = " ".join(tail) if tail else None
        self._prev_tokens = tokens
        return StabilizedUpdate(final_text=final_text, partial_text=partial_text)

    def flush(self) -> str | None:
        if not self._prev_tokens:
            return None
        remainder = self._prev_tokens[self._committed_count :]
        self._prev_tokens = []
        self._committed_count = 0
        self._pending_prefix = []
        self._stable_hits = 0
        return " ".join(remainder) if remainder else None
