# ADR-0015: Structured Logging and Uniform Error Envelopes

- **Status:** Accepted
- **Context:** Multi-service API debugging and future OpenTelemetry correlation require machine-readable logs, propagated request IDs, and predictable HTTP error payloads.
- **Options considered:**
  - *`structlog` JSON logging + `X-Request-ID` middleware + global FastAPI exception handlers returning `{"error": {...}}`* — Pros: every log line carries `request_id`/`method`/`path`, every error (domain, validation, HTTP, unhandled 500) shares one schema without leaking tracebacks. Cons: small middleware setup upfront.
  - *Default FastAPI `HTTPException` `{"detail": ...}` + plain text logs* — Pros: zero setup. Cons: inconsistent validation vs app error shapes and hard to query in log aggregators.
- **Decision:** Configure `structlog` JSON output to stdout, bind `X-Request-ID` (echoed or generated UUIDv4) in `RequestContextMiddleware`, and register global exception handlers returning `{"error": {"code", "message", "request_id", "details?"}}`.
- **Why:** Establishes clean observability and client error handling contracts before Phase 2-4 complexity arrives.
- **Consequences:** Unhandled exceptions log full tracebacks internally while returning a generic `500 INTERNAL_SERVER_ERROR` envelope to callers.
- **Revisit-when:** Phase 4 adds OpenTelemetry trace/span IDs (bind `trace_id`/`span_id` into the same `structlog.contextvars` processor chain).
