import httpx

from app.voice.interface import VoiceTranscription


class HttpVoiceClient:
    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout = timeout_seconds
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        return {"X-Internal-Token": self._token}

    async def transcribe(self, audio_bytes: bytes, filename: str) -> VoiceTranscription:
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            resp = await client.post(
                f"{self._base_url}/stt",
                headers=self._headers(),
                files={"file": (filename, audio_bytes, "audio/wav")},
            )
        resp.raise_for_status()
        body = resp.json()
        return VoiceTranscription(
            text=str(body["text"]),
            language=str(body.get("language", "en")),
            duration_seconds=max(1, int(body.get("duration_seconds", 1))),
        )

    async def synthesize(self, text: str) -> bytes:
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            resp = await client.post(
                f"{self._base_url}/tts",
                headers=self._headers(),
                json={"text": text},
            )
        resp.raise_for_status()
        return resp.content
