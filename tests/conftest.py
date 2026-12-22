import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from dotenv import load_dotenv
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from nexus.main import create_app
from nexus.modules.auth import models as _auth_models  # noqa: F401
from nexus.modules.chat import models as _chat_models  # noqa: F401
from nexus.modules.models import models as _model_models  # noqa: F401
from nexus.modules.observability import models as _obs_models  # noqa: F401
from nexus.modules.rag import models as _rag_models  # noqa: F401
from nexus.modules.training import models as _training_models  # noqa: F401
from nexus.shared.config import get_settings
from nexus.shared.db.base import Base
from nexus.shared.db.session import get_db_session


@pytest.fixture(scope="session", autouse=True)
def configure_test_env() -> None:
    """Load test env vars and clear cached settings before running tests."""
    load_dotenv(".env.test", override=False)

    os.environ.setdefault("ENVIRONMENT", "development")
    os.environ.setdefault(
        "TEST_DATABASE_URL",
        "postgresql+asyncpg://nexus:nexus_dev_password@localhost:5432/nexus_test",
    )
    os.environ.setdefault("DATABASE_URL", os.environ["TEST_DATABASE_URL"])
    os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-at-least-32-bytes-long")
    os.environ.setdefault("JWT_ALGORITHM", "HS256")
    os.environ.setdefault("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "15")
    os.environ.setdefault("ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))

    get_settings.cache_clear()


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Reset schema on nexus_test and yield an isolated AsyncSession."""
    test_db_url = os.environ["TEST_DATABASE_URL"]
    engine = create_async_engine(test_db_url, pool_pre_ping=True)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )

    async with engine.begin() as conn:
        await conn.execute(text('CREATE EXTENSION IF NOT EXISTS "vector"'))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        yield session
        await session.rollback()

    await engine.dispose()


@pytest_asyncio.fixture
async def api_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Yield an AsyncClient connected to FastAPI using the per-test db_session."""
    app = create_app()

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db_session] = _override_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    app.dependency_overrides.clear()
