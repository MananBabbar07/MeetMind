from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class VoiceTranscription:
    text: str
    language: str
    duration_seconds: int


class VoiceClient(Protocol):
    async def transcribe(self, audio_bytes: bytes, filename: str) -> VoiceTranscription: ...
    async def synthesize(self, text: str) -> bytes: ...
