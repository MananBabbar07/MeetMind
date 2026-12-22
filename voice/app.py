import os
import subprocess
import tempfile
import wave
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

VOICE_TOKEN = os.getenv("VOICE_SERVICE_TOKEN", "change-this-internal-voice-token")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_LIVE_MODEL = os.getenv("WHISPER_LIVE_MODEL", "base")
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


class LiveWord(BaseModel):
    word: str
    start_ms: int
    end_ms: int
    probability: float = 1.0


class LiveWindowResponse(BaseModel):
    text: str
    language: str
    duration_ms: int
    has_speech: bool
    words: list[LiveWord]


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


def _pcm16_to_wav_file(pcm_bytes: bytes, path: Path, sample_rate: int = 16000) -> int:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    samples = len(pcm_bytes) // 2
    return int((samples * 1000) / max(1, sample_rate))


@app.post(
    "/live/transcribe-window",
    response_model=LiveWindowResponse,
    dependencies=[Depends(verify_internal_token)],
)
async def transcribe_live_window(
    file: UploadFile = File(...),
) -> LiveWindowResponse:
    from faster_whisper import WhisperModel

    raw = await file.read()
    if len(raw) < 2:
        return LiveWindowResponse(
            text="",
            language="en",
            duration_ms=0,
            has_speech=False,
            words=[],
        )
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
        path = Path(tmp.name)
        if raw[:4] == b"RIFF":
            path.write_bytes(raw)
            duration_ms = _audio_duration_seconds(path) * 1000
        else:
            duration_ms = _pcm16_to_wav_file(raw, path)
        model = WhisperModel(
            WHISPER_LIVE_MODEL,
            device=WHISPER_DEVICE,
            compute_type=WHISPER_COMPUTE_TYPE,
        )
        segments, info = model.transcribe(
            str(path),
            vad_filter=True,
            word_timestamps=True,
        )
        words: list[LiveWord] = []
        texts: list[str] = []
        for seg in segments:
            seg_text = str(seg.text).strip()
            if seg_text:
                texts.append(seg_text)
            for w in seg.words or []:
                token = str(w.word).strip()
                if not token:
                    continue
                words.append(
                    LiveWord(
                        word=token,
                        start_ms=int(float(w.start) * 1000),
                        end_ms=int(float(w.end) * 1000),
                        probability=float(getattr(w, "probability", 1.0)),
                    )
                )
        joined = " ".join(texts).strip()
        return LiveWindowResponse(
            text=joined,
            language=str(info.language or "en"),
            duration_ms=duration_ms,
            has_speech=bool(joined),
            words=words,
        )
