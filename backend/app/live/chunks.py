import io
import uuid
import wave

from app.storage.interface import Storage


def pcm16_chunk_key(org_id: uuid.UUID, meeting_id: uuid.UUID, index: int) -> str:
    return f"meetings/{org_id}/{meeting_id}/live_chunks/{index:08d}.pcm"


async def persist_pcm_chunk(
    storage: Storage,
    org_id: uuid.UUID,
    meeting_id: uuid.UUID,
    index: int,
    pcm16: bytes,
) -> str:
    key = pcm16_chunk_key(org_id, meeting_id, index)
    await storage.put_bytes(key, pcm16, "application/octet-stream")
    return key


def wrap_pcm16_as_wav(pcm16: bytes, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16)
    return buf.getvalue()


async def assemble_meeting_wav(
    storage: Storage,
    org_id: uuid.UUID,
    meeting_id: uuid.UUID,
    chunk_keys: list[str],
    sample_rate: int = 16000,
) -> tuple[str, int, int]:
    parts: list[bytes] = []
    for key in sorted(chunk_keys):
        if await storage.exists(key):
            parts.append(await storage.get_bytes(key))
    pcm = b"".join(parts)
    if not pcm:
        pcm = b"\x00\x00" * sample_rate
    wav_bytes = wrap_pcm16_as_wav(pcm, sample_rate=sample_rate)
    storage_key = f"meetings/{org_id}/{meeting_id}/original.wav"
    await storage.put_bytes(storage_key, wav_bytes, "audio/wav")
    duration_seconds = max(1, (len(pcm) // 2 + sample_rate - 1) // sample_rate)
    return storage_key, len(wav_bytes), duration_seconds
