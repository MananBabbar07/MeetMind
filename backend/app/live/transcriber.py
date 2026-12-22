import struct
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.config import Settings


@dataclass(frozen=True)
class LiveWord:
    word: str
    start_ms: int
    end_ms: int
    probability: float = 1.0


@dataclass(frozen=True)
class LiveTranscriptWindow:
    text: str
    language: str
    duration_ms: int
    has_speech: bool
    words: list[LiveWord]


class LiveTranscriber(Protocol):
    async def transcribe_window(
        self,
        pcm16: bytes,
        *,
        sample_rate: int = 16000,
    ) -> LiveTranscriptWindow: ...


def _is_non_silent(pcm16: bytes) -> bool:
    if len(pcm16) < 2:
        return False
    count = min(len(pcm16) // 2, 1600)
    samples = struct.unpack(f"<{count}h", pcm16[: count * 2])
    return any(abs(s) > 10 for s in samples)


class FakeLiveTranscriber:
    def __init__(self, script_phrases: list[str] | None = None) -> None:
        self._phrases = script_phrases or [
            "We decided to launch the new live meeting pipeline on Monday.",
            "Alex will verify the staging deployment before Friday afternoon.",
            "Should we keep live retention at thirty days for beta orgs?",
        ]
        self._counter = 0

    async def transcribe_window(
        self,
        pcm16: bytes,
        *,
        sample_rate: int = 16000,
    ) -> LiveTranscriptWindow:
        duration_ms = int((len(pcm16) // 2) * 1000 / max(1, sample_rate))
        if len(pcm16) < 2:
            return LiveTranscriptWindow(
                text="",
                language="en",
                duration_ms=0,
                has_speech=False,
                words=[],
            )
        phrase = self._phrases[self._counter % len(self._phrases)]
        self._counter += 1
        tokens = phrase.split()
        step_ms = max(120, duration_ms // max(1, len(tokens)))
        words = [
            LiveWord(
                word=tok,
                start_ms=idx * step_ms,
                end_ms=(idx + 1) * step_ms,
                probability=0.95,
            )
            for idx, tok in enumerate(tokens)
        ]
        _ = _is_non_silent(pcm16)
        return LiveTranscriptWindow(
            text=phrase,
            language="en",
            duration_ms=duration_ms,
            has_speech=True,
            words=words,
        )


class HttpLiveTranscriber:
    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        timeout_seconds: float = 15.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout = timeout_seconds

    async def transcribe_window(
        self,
        pcm16: bytes,
        *,
        sample_rate: int = 16000,
    ) -> LiveTranscriptWindow:
        _ = sample_rate
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                f"{self._base_url}/live/transcribe-window",
                headers={"X-Internal-Token": self._token},
                files={"file": ("window.pcm", pcm16, "application/octet-stream")},
            )
            response.raise_for_status()
            body = response.json()
        words = [
            LiveWord(
                word=str(w["word"]),
                start_ms=int(w["start_ms"]),
                end_ms=int(w["end_ms"]),
                probability=float(w.get("probability", 1.0)),
            )
            for w in body.get("words", [])
        ]
        return LiveTranscriptWindow(
            text=str(body.get("text", "")),
            language=str(body.get("language", "en")),
            duration_ms=int(body.get("duration_ms", 0)),
            has_speech=bool(body.get("has_speech", False)),
            words=words,
        )


def build_live_transcriber(settings: Settings) -> LiveTranscriber:
    if settings.live_transcriber_backend == "http":
        return HttpLiveTranscriber(
            base_url=settings.voice_service_url,
            token=settings.voice_service_token,
            timeout_seconds=min(settings.voice_timeout_seconds, 15.0),
        )
    return FakeLiveTranscriber()
