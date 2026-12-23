from __future__ import annotations

import time
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


current_trace_id: ContextVar[str | None] = ContextVar("current_trace_id", default=None)
current_request_id: ContextVar[str | None] = ContextVar("current_request_id", default=None)


class TraceContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        trace_id = request.headers.get("X-Trace-ID") or str(uuid.uuid4())

        req_token = current_request_id.set(request_id)
        trace_token = current_trace_id.set(trace_id)
        started = time.perf_counter()

        try:
            response = await call_next(request)
        finally:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            _ = elapsed_ms  # Hook into structlog/JSON logger if desired
            current_request_id.reset(req_token)
            current_trace_id.reset(trace_token)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Trace-ID"] = trace_id
        return response
    