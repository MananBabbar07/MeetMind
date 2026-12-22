from pathlib import Path

from fastapi import status

from app.errors import AppError

ALLOWED_AUDIO_EXTENSIONS: dict[str, str] = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "m4a": "audio/mp4",
    "ogg": "audio/ogg",
    "webm": "audio/webm",
    "mp4": "video/mp4",
}


def detect_extension_from_magic(header: bytes) -> str | None:
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return "wav"
    if header.startswith(b"OggS"):
        return "ogg"
    if header.startswith(b"ID3") or (
        len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0
    ):
        return "mp3"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return "webm"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        brand = header[8:12]
        if brand in (b"M4A ", b"M4B ", b"M4P "):
            return "m4a"
        return "mp4"
    return None


def validate_audio_upload(filename: str, data: bytes, max_bytes: int) -> tuple[str, str]:
    if not data:
        raise AppError(
            code="EMPTY_AUDIO_UPLOAD",
            message="Uploaded audio file is empty",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if len(data) > max_bytes:
        raise AppError(
            code="UPLOAD_TOO_LARGE",
            message="Uploaded file exceeds maximum allowed size",
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            details={"size_bytes": len(data), "max_bytes": max_bytes},
        )
    ext = Path(filename).suffix.lstrip(".").lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise AppError(
            code="UNSUPPORTED_AUDIO_FORMAT",
            message=f"Unsupported audio extension: {ext or 'none'}",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            details={"allowed": sorted(ALLOWED_AUDIO_EXTENSIONS.keys())},
        )
    detected = detect_extension_from_magic(data[:32])
    if detected is None:
        raise AppError(
            code="INVALID_AUDIO_MAGIC_BYTES",
            message="File content does not match a supported audio container",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )
    mp4_family = {"mp4", "m4a"}
    if detected != ext and not (detected in mp4_family and ext in mp4_family):
        raise AppError(
            code="AUDIO_FORMAT_MISMATCH",
            message=f"File extension .{ext} does not match detected .{detected} content",
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )
    return ext, ALLOWED_AUDIO_EXTENSIONS[ext]
