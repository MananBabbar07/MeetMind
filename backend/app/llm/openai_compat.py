import asyncio
import time
from typing import Any

import httpx

from app.llm.interface import (
    LLMCompletionRequest,
    LLMCompletionResponse,
    LLMProviderConfig,
    estimate_cost_usd,
)


class OpenAICompatibleProvider:
    def __init__(
        self,
        config: LLMProviderConfig,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config
        self._transport = transport
        self.provider_name: str = config.provider
        self.default_model: str = config.model

    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        model = request.model or self._config.model
        url = f"{self._config.base_url.rstrip('/')}/chat/completions"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self._config.api_key:
            headers["Authorization"] = f"Bearer {self._config.api_key}"

        payload: dict[str, Any] = {
            "model": model,
            "messages": [msg.model_dump() for msg in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}

        attempts = max(1, self._config.max_retries + 1)
        last_exc: Exception | None = None
        for attempt in range(attempts):
            started = time.perf_counter()
            try:
                async with httpx.AsyncClient(
                    timeout=self._config.timeout_seconds,
                    transport=self._transport,
                ) as client:
                    response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                body = response.json()
                choice = body["choices"][0]["message"]["content"]
                usage = body.get("usage", {})
                prompt_tokens = int(usage.get("prompt_tokens", 0))
                completion_tokens = int(usage.get("completion_tokens", 0))
                latency_ms = int((time.perf_counter() - started) * 1000)
                return LLMCompletionResponse(
                    content=str(choice),
                    model=str(body.get("model", model)),
                    provider=self.provider_name,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost_usd=estimate_cost_usd(
                        self.provider_name,
                        model,
                        prompt_tokens,
                        completion_tokens,
                    ),
                    latency_ms=latency_ms,
                )
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                last_exc = exc
                if attempt + 1 < attempts:
                    await asyncio.sleep(0.2 * (2**attempt))

        raise RuntimeError(f"LLM completion failed after {attempts} attempts: {last_exc}")


class OllamaProvider(OpenAICompatibleProvider):
    def __init__(
        self,
        config: LLMProviderConfig,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(config.model_copy(update={"provider": "ollama"}), transport=transport)
