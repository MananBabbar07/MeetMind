import json

import httpx
import pytest
from pydantic import BaseModel

from app.llm.fake import FakeLLMProvider
from app.llm.interface import (
    LLMCompletionRequest,
    LLMMessage,
    LLMProviderConfig,
    complete_structured,
    estimate_cost_usd,
)
from app.llm.openai_compat import OllamaProvider, OpenAICompatibleProvider


class _SimpleSchema(BaseModel):
    answer: int


async def test_openai_compatible_provider_retries_and_cost() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert request.headers["Authorization"] == "Bearer test-key"
        if attempts == 1:
            return httpx.Response(503, json={"error": "temporary"})
        return httpx.Response(
            200,
            json={
                "model": "gpt-4o-mini",
                "choices": [{"message": {"content": '{"answer": 42}'}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
            },
        )

    config = LLMProviderConfig(
        provider="openai",
        base_url="https://api.example.com/v1",
        api_key="test-key",
        model="gpt-4o-mini",
        max_retries=2,
    )
    provider = OpenAICompatibleProvider(config, transport=httpx.MockTransport(handler))
    resp = await provider.complete(
        LLMCompletionRequest(
            messages=[LLMMessage(role="user", content="hi")],
            json_mode=True,
        )
    )
    assert attempts == 2
    assert resp.cost_usd == pytest.approx(estimate_cost_usd("openai", "gpt-4o-mini", 1000, 500))
    assert json.loads(resp.content)["answer"] == 42


async def test_ollama_provider_zero_cost() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "llama3.2:3b",
                "choices": [{"message": {"content": '{"answer": 7}'}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20},
            },
        )

    config = LLMProviderConfig(
        provider="ollama",
        base_url="http://localhost:11434/v1",
        api_key="ollama",
        model="llama3.2:3b",
    )
    provider = OllamaProvider(config, transport=httpx.MockTransport(handler))
    parsed, resp = await complete_structured(
        provider,
        LLMCompletionRequest(messages=[LLMMessage(role="user", content="seven")]),
        _SimpleSchema,
    )
    assert parsed.answer == 7
    assert resp.cost_usd == 0.0
    assert resp.provider == "ollama"


async def test_complete_structured_repairs_invalid_json_once() -> None:
    call_count = 0

    def responder(_req: LLMCompletionRequest) -> str:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return "not json at all"
        return '```json\n{"answer": 99}\n```'

    provider = FakeLLMProvider(responder=responder)
    parsed, _resp = await complete_structured(
        provider,
        LLMCompletionRequest(messages=[LLMMessage(role="user", content="give answer")]),
        _SimpleSchema,
    )
    assert parsed.answer == 99
    assert call_count == 2
