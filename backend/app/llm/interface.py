from typing import Literal, Protocol

from pydantic import BaseModel, Field

from app.config import Settings


class LLMMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class LLMCompletionRequest(BaseModel):
    messages: list[LLMMessage]
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, gt=0)
    model: str | None = None


class LLMCompletionResponse(BaseModel):
    content: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMProviderConfig(BaseModel):
    provider: Literal["ollama", "openai"]
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 60.0


class LLMProvider(Protocol):
    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse: ...


def build_llm_config(settings: Settings) -> LLMProviderConfig:
    return LLMProviderConfig(
        provider=settings.llm_provider,
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
    )
