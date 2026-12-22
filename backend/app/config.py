from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "MeetMind"
    environment: Literal["local", "test", "staging", "production"] = "local"
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "postgresql+asyncpg://meetmind:meetmind@postgres:5432/meetmind"
    db_pool_size: int = 10
    db_max_overflow: int = 20

    redis_url: str = "redis://redis:6379/0"
    celery_broker_url: str = "redis://redis:6379/2"
    celery_result_backend: str = "redis://redis:6379/3"
    celery_default_queue: str = "default"
    celery_ml_queue: str = "ml"

    storage_backend: Literal["s3", "local"] = "s3"
    s3_endpoint_url: str = "http://minio:9000"
    s3_public_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "meetmind-audio"
    s3_region: str = "us-east-1"
    local_storage_path: str = "/data/meetmind-storage"
    max_upload_bytes: int = 524_288_000

    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    hf_token: str = ""
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_backend: Literal["hash", "sentence_transformers"] = "hash"
    transcriber_backend: Literal["stub", "faster_whisper"] = "stub"
    diarizer_backend: Literal["stub", "pyannote"] = "stub"
    pii_backend: Literal["regex", "presidio"] = "regex"
    normalizer_backend: Literal["wav", "ffmpeg"] = "wav"

    retrieval_vector_top_k: int = 30
    retrieval_fts_top_k: int = 30
    retrieval_top_k: int = 8
    retrieval_rrf_k: int = 60
    retrieval_max_cosine_distance: float = 0.55

    voice_backend: Literal["fake", "http"] = "fake"
    voice_service_url: str = "http://voice:8080"
    voice_service_token: str = "change-this-internal-voice-token"
    voice_timeout_seconds: float = 30.0
    tts_cache_ttl_seconds: int = 3600

    jwt_secret_key: str = Field(
        default="change-this-secret-key-to-a-long-random-value-at-least-32-chars",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    default_org_max_meeting_minutes: int = 600
    default_org_max_storage_bytes: int = 10_737_418_240
    default_org_max_requests: int = 10_000
    default_org_max_voice_seconds: int = 36_000
    default_org_max_live_minutes: int = 300
    default_org_max_concurrent_live_sessions: int = 10

    pii_encryption_keys: str = ""
    pii_active_key_id: str = "v1"

    email_backend: Literal["console", "smtp", "fake"] = "console"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "no-reply@meetmind.local"
    smtp_use_tls: bool = True

    consent_notice_version: str = "2026-01"

    whisper_live_model: str = "base"
    live_transcriber_backend: Literal["fake", "http"] = "fake"
    live_agent_interval_seconds: int = 75
    live_disconnect_grace_seconds: int = 60
    live_state_ttl_seconds: int = 600
    live_queue_max_frames: int = 200
    live_window_seconds: int = 8
    live_max_window_seconds: int = 24
    live_chunk_persist_seconds: int = 10

    invitation_expire_hours: int = 72

    llm_provider: Literal["fake", "ollama", "openai"] = "fake"
    llm_base_url: str = "http://host.docker.internal:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "llama3.2:3b"
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2

    judge_llm_provider: Literal["", "fake", "ollama", "openai"] = ""
    judge_llm_base_url: str = ""
    judge_llm_api_key: str = ""
    judge_llm_model: str = ""

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    otel_enabled: bool = False
    otel_service_name: str = "meetmind-backend"
    otel_exporter_endpoint: str = "http://otel-collector:4318/v1/traces"

    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 30
    rate_limit_upload_per_minute: int = 20
    rate_limit_qa_per_minute: int = 60
    rate_limit_ws_per_minute: int = 30

    seed_org_name: str = "MeetMind Demo"
    seed_org_slug: str = "meetmind-demo"
    seed_default_password: str = "DemoPassword123!"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
