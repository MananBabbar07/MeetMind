import io
import struct
import wave

from app.voice.interface import VoiceTranscription


def _silent_wav(duration_seconds: int = 1, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack("<h", 0) * (sample_rate * duration_seconds))
    return buf.getvalue()


class FakeVoiceClient:
    def __init__(self, default_transcript: str = "What was decided about launch?") -> None:
        self._default_transcript = default_transcript

    async def transcribe(self, audio_bytes: bytes, filename: str) -> VoiceTranscription:
        _ = filename
        duration = 1
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                frames = wf.getnframes()
                rate = max(1, wf.getframerate())
                duration = max(1, int((frames + rate - 1) // rate)) if frames > 0 else 1
        except wave.Error:
            duration = max(1, len(audio_bytes) // 32000)
        return VoiceTranscription(
            text=self._default_transcript,
            language="en",
            duration_seconds=duration,
        )

    async def synthesize(self, text: str) -> bytes:
        duration = max(1, min(5, len(text.split()) // 4 + 1))
        return _silent_wav(duration_seconds=duration)
