import importlib
from contextlib import nullcontext
from typing import Any

from app.config import Settings

_TRACER: Any = None


def configure_telemetry(settings: Settings) -> bool:
    global _TRACER
    if not settings.otel_enabled:
        return False
    try:
        trace_mod = importlib.import_module("opentelemetry.trace")
        sdk_mod = importlib.import_module("opentelemetry.sdk.trace")
        export_mod = importlib.import_module("opentelemetry.sdk.trace.export")
        otlp_mod = importlib.import_module("opentelemetry.exporter.otlp.proto.http.trace_exporter")
        res_mod = importlib.import_module("opentelemetry.sdk.resources")
        resource = res_mod.Resource.create({"service.name": settings.otel_service_name})
        provider = sdk_mod.TracerProvider(resource=resource)
        exporter = otlp_mod.OTLPSpanExporter(endpoint=settings.otel_exporter_endpoint)
        provider.add_span_processor(export_mod.BatchSpanProcessor(exporter))
        trace_mod.set_tracer_provider(provider)
        _TRACER = trace_mod.get_tracer(settings.otel_service_name)
        return True
    except Exception:
        return False


def current_trace_id() -> str | None:
    if _TRACER is None:
        return None
    try:
        trace_mod = importlib.import_module("opentelemetry.trace")
        span = trace_mod.get_current_span()
        ctx = span.get_span_context()
        if ctx and ctx.trace_id:
            return format(ctx.trace_id, "032x")
    except Exception:
        return None
    return None


def start_span(name: str, attributes: dict[str, str | int | float] | None = None) -> Any:
    if _TRACER is None:
        return nullcontext()
    return _TRACER.start_as_current_span(name, attributes=attributes or {})
