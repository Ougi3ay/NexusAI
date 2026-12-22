import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from nexus.modules.agent.router import router as agent_router
from nexus.modules.auth.router import router as auth_router
from nexus.modules.chat.router import router as chat_router
from nexus.modules.models.router import router as models_router
from nexus.modules.observability.metrics import Timer, metrics_registry
from nexus.modules.observability.rate_limiter import (
    RateLimitExceededError,
    SlidingWindowRateLimiter,
)
from nexus.modules.observability.router import router as observability_router
from nexus.modules.rag.router import router as rag_router
from nexus.modules.tools.router import router as tools_router
from nexus.modules.training.router import router as training_router
from nexus.shared.config import get_settings
from nexus.shared.db.session import dispose_engine, get_engine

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
    return app


app = create_app()
