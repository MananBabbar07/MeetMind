import json
import re
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from app.config import Settings

PROVIDER_PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4o": (0.0025, 0.01),
    "llama-3.1-8b-instant": (0.00005, 0.00008),
}


class LLMMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class LLMCompletionRequest(BaseModel):
    messages: list[LLMMessage]
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, gt=0)
    model: str | None = None
    json_mode: bool = False
    agent_name: str = "generic"


class LLMCompletionResponse(BaseModel):
    content: str
    model: str
    provider: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0


class LLMProviderConfig(BaseModel):
    provider: Literal["fake", "ollama", "openai"]
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 60.0
    max_retries: int = 2


class LLMProvider(Protocol):
    provider_name: str
    default_model: str

    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse: ...


def estimate_cost_usd(
    provider: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    if provider in ("fake", "ollama"):
        return 0.0
    rates = PROVIDER_PRICING_PER_1K.get(model, (0.0005, 0.0015))
    return round(
        (prompt_tokens / 1000.0) * rates[0] + (completion_tokens / 1000.0) * rates[1],
        8,
    )


def extract_json_object(raw_text: str) -> str:
    stripped = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", stripped)
    if fenced:
        return fenced.group(1).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end > start:
        return stripped[start : end + 1]
    return stripped


async def complete_structured[T: BaseModel](
    provider: LLMProvider,
    request: LLMCompletionRequest,
    schema: type[T],
    max_validation_attempts: int = 2,
) -> tuple[T, LLMCompletionResponse]:
    total_prompt_tokens = 0
    total_completion_tokens = 0
    total_cost = 0.0
    total_latency = 0
    messages = list(request.messages)
    last_error: Exception | None = None
    last_response: LLMCompletionResponse | None = None

    for _attempt in range(max_validation_attempts):
        attempt_req = request.model_copy(update={"messages": messages, "json_mode": True})
        response = await provider.complete(attempt_req)
        last_response = response
        total_prompt_tokens += response.prompt_tokens
        total_completion_tokens += response.completion_tokens
        total_cost += response.cost_usd
        total_latency += response.latency_ms
        try:
            payload_text = extract_json_object(response.content)
            parsed = json.loads(payload_text)
            validated = schema.model_validate(parsed)
            aggregate = response.model_copy(
                update={
                    "prompt_tokens": total_prompt_tokens,
                    "completion_tokens": total_completion_tokens,
                    "cost_usd": round(total_cost, 8),
                    "latency_ms": total_latency,
                }
            )
            return validated, aggregate
        except Exception as exc:
            last_error = exc
            messages.append(LLMMessage(role="assistant", content=response.content))
            messages.append(
                LLMMessage(
                    role="user",
                    content=(
                        f"Your previous output failed JSON schema validation: {exc}. "
                        "Return ONLY valid JSON matching the requested schema."
                    ),
                )
            )

    assert last_response is not None
    raise ValueError(f"Structured output validation failed: {last_error}") from last_error


def build_llm_config(settings: Settings) -> LLMProviderConfig:
    return LLMProviderConfig(
        provider=settings.llm_provider,
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )


def build_judge_llm_config(settings: Settings) -> LLMProviderConfig:
    provider = settings.judge_llm_provider or settings.llm_provider
    return LLMProviderConfig(
        provider=provider,
        base_url=settings.judge_llm_base_url or settings.llm_base_url,
        api_key=settings.judge_llm_api_key or settings.llm_api_key,
        model=settings.judge_llm_model or settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )
