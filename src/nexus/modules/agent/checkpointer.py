from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import dict_row

from nexus.shared.config import get_settings


def _to_psycopg_conninfo(database_url: str) -> str:
    """Convert SQLAlchemy asyncpg URL to a libpq/psycopg connection string."""
    if database_url.startswith("postgresql+asyncpg://"):
        return "postgresql://" + database_url.removeprefix("postgresql+asyncpg://")
    return database_url


@asynccontextmanager
async def get_postgres_checkpointer(
    *,
    run_setup: bool = False,
) -> AsyncGenerator[AsyncPostgresSaver]:
    """Yield an AsyncPostgresSaver backed by PostgreSQL."""
    settings = get_settings()
    conninfo = _to_psycopg_conninfo(settings.database_url)
    async with await AsyncConnection.connect(
        conninfo,
        autocommit=True,
        prepare_threshold=None,
        row_factory=dict_row,
    ) as conn:
        checkpointer = AsyncPostgresSaver(conn)
        if run_setup:
            await checkpointer.setup()
        yield checkpointer