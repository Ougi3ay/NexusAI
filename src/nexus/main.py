from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from nexus.modules.agent.router import router as agent_router
from nexus.modules.auth.router import router as auth_router
from nexus.modules.chat.router import router as chat_router
from nexus.modules.models.router import router as models_router
from nexus.modules.observability.router import router as observability_router
from nexus.modules.rag.router import router as rag_router
from nexus.modules.tools.router import router as tools_router
from nexus.modules.training.router import router as training_router
from nexus.modules.training.worker import lifespan
from nexus.shared.config import get_settings
from nexus.shared.middleware.header import SecurityHeadersMiddleware
from nexus.shared.middleware.limit import RateLimitMiddleware
from nexus.shared.middleware.trace import TraceContextMiddleware

logger = logging.getLogger("nexus.main")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="NexusAI Platform API",
        version="0.1.0",
        lifespan=lifespan,
    )

    cors_origins = list(getattr(settings, "cors_origins", ["http://localhost:3000", "http://localhost:5173"]))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(
        RateLimitMiddleware,
        requests_per_minute=int(getattr(settings, "rate_limit_rpm", 120)),
        stream_requests_per_minute=int(getattr(settings, "stream_rate_limit_rpm", 30)),
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(TraceContextMiddleware)

    @app.get("/health", tags=["system"])
    async def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth_router)
    app.include_router(models_router)
    app.include_router(observability_router)
    app.include_router(tools_router)
    app.include_router(rag_router)
    app.include_router(agent_router)
    app.include_router(chat_router)
    app.include_router(training_router)

    return app


app = create_app()