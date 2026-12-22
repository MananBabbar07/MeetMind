import time
import uuid
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.logging import get_logger
from app.observability.telemetry import current_trace_id

REQUEST_ID_HEADER = "X-Request-ID"
TRACE_ID_HEADER = "X-Trace-ID"
logger = get_logger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming_id = request.headers.get(REQUEST_ID_HEADER)
        cleaned = incoming_id.strip() if incoming_id else ""
        request_id = cleaned or str(uuid.uuid4())
        request.state.request_id = request_id

        trace_id = current_trace_id()
        structlog.contextvars.clear_contextvars()
        context_vars: dict[str, str] = {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
        }
        if trace_id is not None:
            context_vars["trace_id"] = trace_id
        structlog.contextvars.bind_contextvars(**context_vars)

        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            logger.error("request_failed", duration_ms=duration_ms)
            raise

        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers[REQUEST_ID_HEADER] = request_id
        if trace_id is not None:
            response.headers[TRACE_ID_HEADER] = trace_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(self), display-capture=(self)"
        )
        logger.info(
            "request_completed",
            status_code=response.status_code,
            duration_ms=duration_ms,
        )
        return response
