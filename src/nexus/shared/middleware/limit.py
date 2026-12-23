from __future__ import annotations
import asyncio
from collections import defaultdict, deque
import time
from typing import Any
from fastapi import Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-client sliding-window rate limiter for API routes (skips /health and SSE preflight)."""

    def __init__(
        self,
        app: Any,
        *,
        requests_per_minute: int = 120,
        stream_requests_per_minute: int = 30,
    ) -> None:
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.stream_requests_per_minute = stream_requests_per_minute
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    def _client_key(self, request: Request) -> str:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token_prefix = auth_header[7:23]
            return f"tok:{token_prefix}"
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return f"ip:{forwarded.split(',')[0].strip()}"
        host = request.client.host if request.client else "unknown"
        return f"ip:{host}"

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if path in ("/health", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)

        is_stream = path.endswith("/stream")
        limit = self.stream_requests_per_minute if is_stream else self.requests_per_minute
        window_seconds = 60.0
        now = time.monotonic()
        bucket_key = f"{'stream' if is_stream else 'api'}:{self._client_key(request)}"

        async with self._lock:
            bucket = self._buckets[bucket_key]
            cutoff = now - window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                retry_after = max(int(bucket[0] + window_seconds - now), 1)
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Rate limit exceeded"},
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

        return await call_next(request)