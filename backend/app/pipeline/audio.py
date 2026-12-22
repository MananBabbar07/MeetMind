import asyncio
import io
import shutil
import subprocess
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from app.config import Settings


@dataclass(frozen=True, slots=True)
class NormalizedAudio:
    wav_bytes: bytes
    duration_seconds: int
    sample_rate: int
    channels: int


class AudioNormalizer(Protocol):
    async def normalize(self, source_bytes: bytes, source_ext: str) -> NormalizedAudio: ...


def _probe_wav_duration_seconds(data: bytes) -> tuple[int, int, int]:
    try:
        with wave.open(io.BytesIO(data), "rb") as wf:
            frames = wf.getnframes()
            rate = max(1, wf.getframerate())
            channels = wf.getnchannels()
            duration = max(1, int((frames + rate - 1) // rate)) if frames > 0 else 1
            return duration, rate, channels
    except wave.Error:
        return 1, 16000, 1


class WavPassThroughNormalizer:
    async def normalize(self, source_bytes: bytes, source_ext: str) -> NormalizedAudio:
        _ = source_ext
        duration, rate, channels = await asyncio.to_thread(
            _probe_wav_duration_seconds, source_bytes
        )
        return NormalizedAudio(
            wav_bytes=source_bytes,
            duration_seconds=duration,
            sample_rate=rate,
            channels=channels,
        )


class FfmpegNormalizer:
    def _run(self, source_bytes: bytes, source_ext: str) -> NormalizedAudio:
        ffmpeg_bin = shutil.which("ffmpeg")
        if ffmpeg_bin is None:
            raise RuntimeError("ffmpeg binary is not installed")
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_path = Path(tmp_dir) / f"input.{source_ext}"
            dst_path = Path(tmp_dir) / "normalized.wav"
            src_path.write_bytes(source_bytes)
            subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    str(src_path),
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "-c:a",
                    "pcm_s16le",
                    str(dst_path),
                ],
                check=True,
                capture_output=True,
            )
            wav_bytes = dst_path.read_bytes()
            duration, rate, channels = _probe_wav_duration_seconds(wav_bytes)
            return NormalizedAudio(
                wav_bytes=wav_bytes,
                duration_seconds=duration,
                sample_rate=rate,
                channels=channels,
            )

    async def normalize(self, source_bytes: bytes, source_ext: str) -> NormalizedAudio:
        return await asyncio.to_thread(self._run, source_bytes, source_ext)


def build_normalizer(settings: Settings) -> AudioNormalizer:
    if settings.normalizer_backend == "ffmpeg" and shutil.which("ffmpeg") is not None:
        return FfmpegNormalizer()
    return WavPassThroughNormalizer()
