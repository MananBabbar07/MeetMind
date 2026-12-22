from app.config import Settings, get_settings
from app.llm.fake import FakeLLMProvider
from app.llm.interface import (
    LLMProvider,
    LLMProviderConfig,
    build_judge_llm_config,
    build_llm_config,
)
from app.llm.openai_compat import OllamaProvider, OpenAICompatibleProvider


def _provider_from_config(config: LLMProviderConfig) -> LLMProvider:
    if config.provider == "fake":
        return FakeLLMProvider(model=config.model)
    if config.provider == "ollama":
        return OllamaProvider(config)
    return OpenAICompatibleProvider(config)


def build_llm_provider(settings: Settings | None = None) -> LLMProvider:
    resolved = settings or get_settings()
    return _provider_from_config(build_llm_config(resolved))


def build_judge_llm_provider(settings: Settings | None = None) -> LLMProvider:
    resolved = settings or get_settings()
    return _provider_from_config(build_judge_llm_config(resolved))
