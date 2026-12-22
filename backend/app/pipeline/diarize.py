import asyncio
import importlib
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from app.config import Settings
from app.db.models.pipeline import DiarizationStatus
from app.pipeline.transcribe import WordTimestamp


@dataclass(frozen=True, slots=True)
class SpeakerTurn:
    speaker_label: str
    start_ms: int
    end_ms: int


@dataclass(frozen=True, slots=True)
class DiarizationResult:
    status: DiarizationStatus
    turns: list[SpeakerTurn]
    error_message: str | None = None


@dataclass(frozen=True, slots=True)
class AlignedWord:
    word: str
    start_ms: int
    end_ms: int
    probability: float
    speaker_label: str


@dataclass(frozen=True, slots=True)
class SpeakerSegmentDraft:
    speaker_label: str
    start_ms: int
    end_ms: int
    text: str
    confidence: float
    words: list[AlignedWord]


class Diarizer(Protocol):
    async def diarize(self, wav_bytes: bytes) -> DiarizationResult: ...


def _overlap_ms(start_a: int, end_a: int, start_b: int, end_b: int) -> int:
    return max(0, min(end_a, end_b) - max(start_a, start_b))


def align_words_to_turns(
    words: list[WordTimestamp],
    turns: list[SpeakerTurn],
    fallback_speaker: str = "Speaker",
) -> list[AlignedWord]:
    aligned: list[AlignedWord] = []
    for word in words:
        best_speaker = fallback_speaker
        best_overlap = 0
        for turn in turns:
            overlap = _overlap_ms(word.start_ms, word.end_ms, turn.start_ms, turn.end_ms)
            if overlap > best_overlap:
                best_overlap = overlap
                best_speaker = turn.speaker_label
        aligned.append(
            AlignedWord(
                word=word.word,
                start_ms=word.start_ms,
                end_ms=word.end_ms,
                probability=word.probability,
                speaker_label=best_speaker,
            )
        )
    return aligned


def group_words_into_segments(
    words: list[AlignedWord],
    *,
    max_gap_ms: int = 1500,
) -> list[SpeakerSegmentDraft]:
    if not words:
        return []
    ordered = sorted(words, key=lambda w: (w.start_ms, w.end_ms))
    groups: list[list[AlignedWord]] = [[ordered[0]]]
    for word in ordered[1:]:
        prev = groups[-1][-1]
        if word.speaker_label == prev.speaker_label and (word.start_ms - prev.end_ms) <= max_gap_ms:
            groups[-1].append(word)
        else:
            groups.append([word])

    segments: list[SpeakerSegmentDraft] = []
    for group in groups:
        avg_conf = sum(w.probability for w in group) / len(group)
        segments.append(
            SpeakerSegmentDraft(
                speaker_label=group[0].speaker_label,
                start_ms=group[0].start_ms,
                end_ms=group[-1].end_ms,
                text=" ".join(w.word for w in group),
                confidence=round(avg_conf, 4),
                words=group,
            )
        )
    return segments


class StubDiarizer:
    def __init__(self, turns: list[SpeakerTurn] | None = None, hf_token: str = "") -> None:
        self._turns = turns
        self._hf_token = hf_token

    async def diarize(self, wav_bytes: bytes) -> DiarizationResult:
        _ = wav_bytes
        if self._turns is not None:
            return DiarizationResult(status=DiarizationStatus.COMPLETED, turns=list(self._turns))
        if not self._hf_token:
            return DiarizationResult(status=DiarizationStatus.SKIPPED_NO_TOKEN, turns=[])
        return DiarizationResult(
            status=DiarizationStatus.COMPLETED,
            turns=[
                SpeakerTurn(speaker_label="SPEAKER_00", start_ms=0, end_ms=4000),
                SpeakerTurn(speaker_label="SPEAKER_01", start_ms=4000, end_ms=8500),
                SpeakerTurn(speaker_label="SPEAKER_02", start_ms=8500, end_ms=13000),
            ],
        )


class PyannoteDiarizer:
    def __init__(self, hf_token: str) -> None:
        self._hf_token = hf_token
        self._pipeline: Any = None

    def _run(self, wav_bytes: bytes) -> DiarizationResult:
        if not self._hf_token:
            return DiarizationResult(status=DiarizationStatus.SKIPPED_NO_TOKEN, turns=[])
        try:
            if self._pipeline is None:
                module = importlib.import_module("pyannote.audio")
                self._pipeline = module.Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-3.1",
                    use_auth_token=self._hf_token,
                )
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
                Path(tmp.name).write_bytes(wav_bytes)
                output = self._pipeline(tmp.name)
                turns: list[SpeakerTurn] = []
                for turn, _track, speaker in output.itertracks(yield_label=True):
                    turns.append(
                        SpeakerTurn(
                            speaker_label=str(speaker),
                            start_ms=int(float(turn.start) * 1000),
                            end_ms=int(float(turn.end) * 1000),
                        )
                    )
                return DiarizationResult(status=DiarizationStatus.COMPLETED, turns=turns)
        except Exception as exc:
            return DiarizationResult(
                status=DiarizationStatus.FAILED_FALLBACK,
                turns=[],
                error_message=str(exc),
            )

    async def diarize(self, wav_bytes: bytes) -> DiarizationResult:
        return await asyncio.to_thread(self._run, wav_bytes)


def build_diarizer(settings: Settings) -> Diarizer:
    if settings.diarizer_backend == "pyannote":
        return PyannoteDiarizer(hf_token=settings.hf_token)
    return StubDiarizer(hf_token=settings.hf_token)
