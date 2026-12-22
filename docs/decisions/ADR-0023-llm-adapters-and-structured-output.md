# ADR-0023: Concrete LLM Adapters, Retries, Cost Accounting, and FakeLLMProvider

- **Status:** Accepted
- **Context:** Phase 2 agents, reviewer, and judge invoke LLMs behind `app/llm/interface.py`. Calls must validate structured JSON with Pydantic, handle transient failures, record tokens/cost, and run deterministically with zero network in tests/CI.
- **Options considered:**
  - *Concrete `OllamaProvider` + `OpenAICompatibleProvider` using `httpx` + `FakeLLMProvider` for tests/CI* — Pros: zero extra SDK bloat, covers Ollama, OpenAI, Groq, OpenRouter, vLLM via `LLM_BASE_URL`, built-in retries with exponential backoff, per-call cost accounting, deterministic offline testing. Cons: manual retry/JSON-parse logic to maintain (~100 LOC).
  - *Install `openai` + `ollama` + `litellm` SDKs* — Pros: prebuilt wrappers. Cons: large transitive dependency tree and harder strict typing under `mypy --strict`.
- **Decision:** Extend `LLMProvider` Protocol in `app/llm/interface.py` to return token counts and estimated `cost_usd`, support `complete` and `complete_structured` (Pydantic validation with repair retry), and implement `OllamaProvider`, `OpenAICompatibleProvider`, and `FakeLLMProvider` via `httpx`. Configure separate judge settings via `JUDGE_LLM_*` env vars (falling back to primary `LLM_*`).
- **Why:** Minimal dependencies, full `mypy --strict` clarity, and rock-solid deterministic CI.
- **Consequences:** Per-call token usage and cost are persisted to `llm_usage` linked to `meeting_id`, `job_id`, `agent_name`, and `prompt_version`.
- **Revisit-when:** Streaming token responses or provider-native batch APIs become necessary.
