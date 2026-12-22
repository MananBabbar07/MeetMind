import os
import subprocess
import tempfile
import wave
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

VOICE_TOKEN = os.getenv("VOICE_SERVICE_TOKEN", "change-this-internal-voice-token")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
PIPER_VOICE = os.getenv("PIPER_VOICE", "/models/en_US-lessac-medium.onnx")

app = FastAPI(title="MeetMind Voice Service", version="0.1.0")


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class STTResponse(BaseModel):
    text: str
    language: str
    duration_seconds: int


def verify_internal_token(x_internal_token: str | None = Header(default=None)) -> None:
    if not VOICE_TOKEN or x_internal_token != VOICE_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid internal voice token",
        )


def _audio_duration_seconds(path: Path) -> int:
    try:
        with wave.open(str(path), "rb") as wf:
            frames = wf.getnframes()
            rate = max(1, wf.getframerate())
            return max(1, int((frames + rate - 1) // rate)) if frames > 0 else 1
    except wave.Error:
        return 1


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/stt", response_model=STTResponse, dependencies=[Depends(verify_internal_token)])
async def stt(file: UploadFile = File(...)) -> STTResponse:
    from faster_whisper import WhisperModel

    data = await file.read()
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
        path = Path(tmp.name)
        path.write_bytes(data)
        duration = _audio_duration_seconds(path)
        model = WhisperModel(WHISPER_MODEL, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE_TYPE)
        segments, info = model.transcribe(str(path), vad_filter=True)
        text = " ".join(str(seg.text).strip() for seg in segments).strip()
        return STTResponse(
            text=text,
            language=str(info.language or "en"),
            duration_seconds=duration,
        )


@app.post("/tts", dependencies=[Depends(verify_internal_token)])
def tts(body: TTSRequest) -> Response:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
        subprocess.run(
            ["piper", "--model", PIPER_VOICE, "--output_file", tmp.name],
            input=body.text.encode("utf-8"),
            check=True,
        )
        return Response(content=Path(tmp.name).read_bytes(), media_type="audio/wav")
