from app.config import Settings, get_settings
from app.voice.fake import FakeVoiceClient
from app.voice.http_client import HttpVoiceClient
from app.voice.interface import VoiceClient


def build_voice_client(settings: Settings | None = None) -> VoiceClient:
    resolved = settings or get_settings()
    if resolved.voice_backend == "http":
        return HttpVoiceClient(
            base_url=resolved.voice_service_url,
            token=resolved.voice_service_token,
            timeout_seconds=resolved.voice_timeout_seconds,
        )
    return FakeVoiceClient()
