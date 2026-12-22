import asyncio
import importlib
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from app.config import Settings


@dataclass(frozen=True, slots=True)
class WordTimestamp:
    word: str
    start_ms: int
    end_ms: int
    probability: float = 1.0


@dataclass(frozen=True, slots=True)
class TranscribedSegment:
    start_ms: int
    end_ms: int
    text: str
    confidence: float
    words: list[WordTimestamp] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class TranscriptionResult:
    language: str
    model_name: str
    segments: list[TranscribedSegment]


class Transcriber(Protocol):
    async def transcribe(self, wav_bytes: bytes) -> TranscriptionResult: ...


class StubTranscriber:
    def __init__(self, script: list[TranscribedSegment] | None = None) -> None:
        self._script = script

    async def transcribe(self, wav_bytes: bytes) -> TranscriptionResult:
        _ = wav_bytes
        if self._script is not None:
            return TranscriptionResult(
                language="en",
                model_name="stub-whisper-small",
                segments=list(self._script),
            )
        default_lines = [
            (
                0,
                4000,
                "Alice: We decided to ship the phase two batch pipeline on Friday.",
            ),
            (
                4000,
                8500,
                "Bob: I will send the updated deployment checklist to alice@example.com.",
            ),
            (
                8500,
                12500,
                "Carol: Open question: should we enable strict judge threshold by default?",
            ),
        ]
        segments: list[TranscribedSegment] = []
        for start_ms, end_ms, text in default_lines:
            tokens = text.split()
            span = max(1, (end_ms - start_ms) // max(1, len(tokens)))
            words = [
                WordTimestamp(
                    word=tok,
                    start_ms=start_ms + idx * span,
                    end_ms=min(end_ms, start_ms + (idx + 1) * span),
                    probability=0.95,
                )
                for idx, tok in enumerate(tokens)
            ]
            segments.append(
                TranscribedSegment(
                    start_ms=start_ms,
                    end_ms=end_ms,
                    text=text,
                    confidence=0.95,
                    words=words,
                )
            )
        return TranscriptionResult(
            language="en",
            model_name="stub-whisper-small",
            segments=segments,
        )


class FasterWhisperTranscriber:
    def __init__(self, model_name: str, device: str, compute_type: str) -> None:
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is None:
            module = importlib.import_module("faster_whisper")
            self._model = module.WhisperModel(
                self._model_name,
                device=self._device,
                compute_type=self._compute_type,
            )
        return self._model

    def _run(self, wav_bytes: bytes) -> TranscriptionResult:
        model = self._load()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
            Path(tmp.name).write_bytes(wav_bytes)
            raw_segments, info = model.transcribe(
                tmp.name,
                word_timestamps=True,
                vad_filter=True,
            )
            segments: list[TranscribedSegment] = []
            for seg in raw_segments:
                words = [
                    WordTimestamp(
                        word=str(w.word).strip(),
                        start_ms=int(float(w.start) * 1000),
                        end_ms=int(float(w.end) * 1000),
                        probability=float(getattr(w, "probability", 1.0)),
                    )
                    for w in (seg.words or [])
                    if str(w.word).strip()
                ]
                segments.append(
                    TranscribedSegment(
                        start_ms=int(float(seg.start) * 1000),
                        end_ms=int(float(seg.end) * 1000),
                        text=str(seg.text).strip(),
                        confidence=float(max(0.0, min(1.0, 1.0 + float(seg.avg_logprob)))),
                        words=words,
                    )
                )
            return TranscriptionResult(
                language=str(info.language or "en"),
                model_name=self._model_name,
                segments=segments,
            )

    async def transcribe(self, wav_bytes: bytes) -> TranscriptionResult:
        return await asyncio.to_thread(self._run, wav_bytes)


def build_transcriber(settings: Settings) -> Transcriber:
    if settings.transcriber_backend == "faster_whisper":
        return FasterWhisperTranscriber(
            model_name=settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
    return StubTranscriber()
