from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from nexus.api.v1.agent import router as agent_router
from nexus.api.v1.auth import router as auth_router
from nexus.api.v1.chat import router as chat_router
from nexus.api.v1.models import router as models_router
from nexus.api.v1.rag import router as rag_router
from nexus.api.v1.tools import router as tools_router
from nexus.api.v1.training import router as training_router
from nexus.core.config import get_settings
from nexus.infrastructure.db.session import dispose_engine, get_engine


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

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(models_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")
    app.include_router(agent_router, prefix="/api/v1")
    app.include_router(tools_router, prefix="/api/v1")
    app.include_router(rag_router, prefix="/api/v1")
    app.include_router(training_router, prefix="/api/v1")
    return app


app = create_app()
