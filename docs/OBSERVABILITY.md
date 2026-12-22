# Observability (`OTel` + `Langfuse` + `/metrics`)

## Overview

- **Prometheus `/metrics`:** Lightweight exposition endpoint exposing `meetmind_live_sessions_active`, `meetmind_live_queue_depth`, `meetmind_caption_latency_ms` histogram (`100..16000 ms`), `meetmind_errors_total{code}`, and `meetmind_llm_cost_usd_total{org_id}`. No Grafana stack is bundled.
- **OpenTelemetry SDK (optional via `OTEL_ENABLED=true`):** Emits spans from FastAPI, live gateway, Celery tasks, and LLM calls (`agent_name`, `provider`, `model`, `prompt_version`, `tokens`, `cost_usd`, `judge_score`) to the OTel Collector (`infra/otel/collector-config.yaml`).
- **Langfuse (self-hosted, Compose profile `obs`):** Receives OTLP/HTTP traces from the collector so every agent, judge, and retrieval span can be inspected with latency, tokens, cost, and score.
- **Request-ID & Trace-ID correlation:** Middleware binds `X-Request-ID` and `trace_id` (when OTel is active) into every `structlog` JSON log line and returns `X-Request-ID` on responses.

## Reading One Meeting End to End

1. Capture the `X-Request-ID` returned by `POST /meetings/{id}/upload` or logged on `live.session_started`.
2. Search structured JSON logs for `meeting_id="<uuid>"` or that `request_id` to inspect every stage duration and grab `trace_id`.
3. Open Langfuse (`http://localhost:3001` under `--profile obs`) and filter traces by `meeting_id` or `trace_id` to inspect agent prompts, token usage, judge scores, and RAG citations.
4. Scrape `GET http://localhost:8000/metrics` to track active live sessions, caption latency buckets, queue depth, error counts, and per-org cumulative USD cost.
