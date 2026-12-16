import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from nexus.api.v1.agent import router as agent_router
from nexus.api.v1.auth import router as auth_router
from nexus.api.v1.chat import router as chat_router
from nexus.api.v1.evals import router as evals_router
from nexus.api.v1.models import router as models_router
from nexus.api.v1.observability import router as observability_router
from nexus.api.v1.rag import router as rag_router
from nexus.api.v1.tools import router as tools_router
from nexus.api.v1.training import router as training_router
from nexus.core.config import get_settings
from nexus.infrastructure.db.session import dispose_engine, get_engine
from nexus.infrastructure.observability.metrics import Timer, metrics_registry
from nexus.infrastructure.observability.rate_limiter import (
    RateLimitExceededError,
    SlidingWindowRateLimiter,
)

_rate_limiter = SlidingWindowRateLimiter(max_requests=300, window_seconds=60.0)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application startup and shutdown resources."""
    engine = get_engine()
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        lifespan=lifespan,
    )

    @app.get("/health", tags=["health"])
    async def healthcheck() -> dict[str, str]:
        return {"status": "ok", "environment": settings.environment}

    @app.middleware("http")
    async def hardening_and_observability_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        client_ip = request.client.host if request.client else "unknown"
        timer = Timer()

        try:
            _rate_limiter.check_and_consume(client_ip)
        except RateLimitExceededError as exc:
            resp = JSONResponse(
                status_code=429,
                content={"detail": str(exc), "request_id": request_id},
                headers={
                    "Retry-After": str(exc.retry_after_seconds),
                    "X-Request-ID": request_id,
                },
            )
            metrics_registry.record_request(
                method=request.method,
                path=request.url.path,
                status_code=429,
                duration_ms=timer.elapsed_ms,
            )
            return resp

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        metrics_registry.record_request(
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=timer.elapsed_ms,
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(models_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")
    app.include_router(agent_router, prefix="/api/v1")
    app.include_router(tools_router, prefix="/api/v1")
    app.include_router(rag_router, prefix="/api/v1")
    app.include_router(training_router, prefix="/api/v1")
    app.include_router(observability_router, prefix="/api/v1")
    app.include_router(evals_router, prefix="/api/v1")
    return app


app = create_app()
