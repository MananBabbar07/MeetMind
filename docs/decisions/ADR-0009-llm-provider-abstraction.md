# ADR-0009: Provider-Agnostic LLM Abstraction

- **Status:** Accepted
- **Context:** MeetMind must avoid free-tier rate limits and vendor lock-in while supporting at least one free/local LLM option and one hosted LLM option via environment configuration.
- **Options considered:**
  - *Thin `LLMProvider` `Protocol` with OpenAI-compatible env config (`ollama` local + `openai` hosted)* — Pros: zero heavy SDK lock-in in Phase 1, cleanly testable with fake providers, supports Ollama, vLLM, OpenAI, and compatible endpoints seamlessly. Cons: provider-specific features (e.g., native JSON schema modes) need adapter mapping in Phase 2.
  - *Hardcode OpenAI SDK directly in agents* — Pros: quickest initial code. Cons: violates constraint, breaks offline/local development, exposed to free-tier limits.
  - *Heavy orchestration framework (LangChain)* — Pros: built-in wrappers. Cons: unnecessary abstraction overhead and dependency churn for deterministic structured pipelines.
- **Decision:** Define `LLMProvider` Protocol, `LLMCompletionRequest`/`LLMCompletionResponse` Pydantic models, and `LLMProviderConfig` (`LLM_PROVIDER=ollama|openai`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_TIMEOUT_SECONDS`) in `app/llm/interface.py`. Concrete adapters and agent prompts land in Phase 2.
- **Why:** Keeps Phase 1 lightweight while guaranteeing zero hardcoded provider coupling before Phase 2 agents begin.
- **Consequences:** Phase 2 implements `OllamaProvider` / `OpenAICompatibleProvider` behind this exact interface with retries, structured output validation, and fallback routing.
- **Revisit-when:** A required model provider lacks an OpenAI-compatible chat completions API.
