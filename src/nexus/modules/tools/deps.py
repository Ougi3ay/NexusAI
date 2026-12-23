from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.observability.deps import get_observability_service
from nexus.modules.observability.service import ObservabilityService
from nexus.modules.tools.builtins import register_builtin_tools
from nexus.modules.tools.registry import ToolRegistry
from nexus.modules.tools.repository import ToolRepository
from nexus.modules.tools.service import ToolExecutionService
from nexus.shared.db.session import get_db_session


@lru_cache
def get_tool_registry() -> ToolRegistry:
    """Singleton in-process tool registry populated with built-in tools."""
    registry = ToolRegistry()
    register_builtin_tools(registry)
    return registry


def get_tool_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ToolRepository:
    return ToolRepository(session)


def get_tool_service(
    repo: Annotated[ToolRepository, Depends(get_tool_repository)],
    registry: Annotated[ToolRegistry, Depends(get_tool_registry)],
    observability: Annotated[ObservabilityService, Depends(get_observability_service)],
) -> ToolExecutionService:
    return ToolExecutionService(repo=repo, registry=registry, observability=observability)