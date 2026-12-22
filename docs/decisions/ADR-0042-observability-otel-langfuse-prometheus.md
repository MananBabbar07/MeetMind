# ADR-0042: Optional OpenTelemetry + Langfuse Profile + Minimal Prometheus `/metrics`

## Status
Accepted

## Context
Phase 4 needs end-to-end LLM/agent/pipeline tracing, request-to-trace correlation, and live-session metrics without bloating default dev startup or adding a heavy Grafana/Tempo/Loki stack.

## Options Considered
1. **Always-on Langfuse + Grafana + Prometheus + Loki**
   - Pros: Full out-of-the-box dashboards.
   - Cons: Heavy RAM/CPU footprint on a single VM and slow dev startup.
2. **Optional OTel -> Collector -> Langfuse (`obs` profile) + lightweight `/metrics` endpoint**
   - Pros: Zero overhead in default dev/CI (`OTEL_ENABLED=false`); self-hosted Langfuse gives rich LLM cost/prompt/judge traces; `/metrics` integrates with any external Prometheus scraper.
   - Cons: Operators enabling dashboards bring their own Prometheus/Grafana scraper.

## Decision
Add `app/observability/{metrics,telemetry}.py`, expose `GET /metrics`, correlate `request_id` with `trace_id` in `structlog`, add `infra/otel/collector-config.yaml`, and add Compose profile `obs` (`otel-collector` + `langfuse`).

## Why
Keeps default Compose fast and lean while providing full production-ready observability when opted in.

## Consequences
- `telemetry.py` imports `opentelemetry` dynamically when `OTEL_ENABLED=true`, avoiding extra base image weight.
- Metrics counters reset on process restart (expected for Prometheus scrape counters).

## Revisit When
Running multi-replica API workers where multiprocess Prometheus aggregation or a managed APM is desired.
