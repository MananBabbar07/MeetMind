import io
import struct
import wave
from pathlib import Path

import pytest

from app.errors import AppError
from app.storage.local import LocalStorage
from app.storage.validation import detect_extension_from_magic, validate_audio_upload


def _make_wav(duration_seconds: int = 1) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(struct.pack("<h", 0) * (16000 * duration_seconds))
    return buf.getvalue()


def test_magic_byte_detection() -> None:
    assert detect_extension_from_magic(_make_wav()) == "wav"
    assert detect_extension_from_magic(b"OggS" + b"\x00" * 12) == "ogg"
    assert detect_extension_from_magic(b"ID3" + b"\x00" * 12) == "mp3"
    assert detect_extension_from_magic(b"\x1a\x45\xdf\xa3" + b"\x00" * 12) == "webm"
    assert detect_extension_from_magic(b"\x00\x00\x00\x18ftypM4A ") == "m4a"
    assert detect_extension_from_magic(b"\x00\x00\x00\x18ftypisom") == "mp4"
    assert detect_extension_from_magic(b"not-audio-at-all") is None


def test_validate_audio_upload_cases() -> None:
    wav = _make_wav()
    ext, content_type = validate_audio_upload("call.wav", wav, max_bytes=1_000_000)
    assert (ext, content_type) == ("wav", "audio/wav")

    with pytest.raises(AppError) as empty_exc:
        validate_audio_upload("call.wav", b"", max_bytes=1000)
    assert empty_exc.value.code == "EMPTY_AUDIO_UPLOAD"

    with pytest.raises(AppError) as big_exc:
        validate_audio_upload("call.wav", wav, max_bytes=10)
    assert big_exc.value.code == "UPLOAD_TOO_LARGE"

    with pytest.raises(AppError) as bad_ext:
        validate_audio_upload("notes.txt", wav, max_bytes=1_000_000)
    assert bad_ext.value.code == "UNSUPPORTED_AUDIO_FORMAT"

    with pytest.raises(AppError) as bad_magic:
        validate_audio_upload("fake.wav", b"not a wav file", max_bytes=1_000_000)
    assert bad_magic.value.code == "INVALID_AUDIO_MAGIC_BYTES"

    with pytest.raises(AppError) as mismatch:
        validate_audio_upload("wrong.mp3", wav, max_bytes=1_000_000)
    assert mismatch.value.code == "AUDIO_FORMAT_MISMATCH"


async def test_local_storage_roundtrip_and_traversal_block(tmp_path: Path) -> None:
    storage = LocalStorage(str(tmp_path))
    assert await storage.exists("a/b.wav") is False
    await storage.put_bytes("a/b.wav", b"hello", "audio/wav")
    assert await storage.exists("a/b.wav") is True
    assert await storage.get_bytes("a/b.wav") == b"hello"
    put_url = await storage.presign_put("a/b.wav", "audio/wav")
    get_url = await storage.presign_get("a/b.wav")
    assert put_url.startswith("file://")
    assert get_url.startswith("file://")
    await storage.delete("a/b.wav")
    assert await storage.exists("a/b.wav") is False

    with pytest.raises(AppError) as missing_exc:
        await storage.get_bytes("missing.wav")
    assert missing_exc.value.status_code == 404

    with pytest.raises(AppError) as traversal_exc:
        await storage.put_bytes("../escape.wav", b"x", "audio/wav")
    assert traversal_exc.value.code == "INVALID_STORAGE_KEY"
