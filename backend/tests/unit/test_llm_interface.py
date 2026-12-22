from app.config import Settings
from app.llm.interface import (
    LLMCompletionRequest,
    LLMCompletionResponse,
    LLMMessage,
    build_llm_config,
)


def test_build_llm_config_supports_local_and_hosted() -> None:
    local = build_llm_config(Settings(llm_provider="ollama", llm_model="llama3.2:3b"))
    assert local.provider == "ollama"
    assert local.model == "llama3.2:3b"

    hosted = build_llm_config(
        Settings(
            llm_provider="openai",
            llm_base_url="https://api.openai.com/v1",
            llm_api_key="sk-test",
            llm_model="gpt-4o-mini",
        )
    )
    assert hosted.provider == "openai"
    assert hosted.base_url == "https://api.openai.com/v1"


def test_llm_request_and_response_schemas() -> None:
    req = LLMCompletionRequest(messages=[LLMMessage(role="user", content="Hello")])
    assert req.temperature == 0.0
    resp = LLMCompletionResponse(content="Hi", model="llama3.2:3b", provider="ollama")
    assert resp.prompt_tokens == 0
