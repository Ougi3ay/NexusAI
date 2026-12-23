from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Any

from fastapi import Depends
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.agent.repository import AgentRepository
from nexus.modules.agent.service import AgentService
from nexus.modules.models.deps import get_model_execution_service
from nexus.modules.models.service import ModelExecutionService
from nexus.modules.observability.deps import get_observability_service
from nexus.modules.observability.service import ObservabilityService
from nexus.modules.rag.deps import get_rag_service
from nexus.modules.rag.service import RagService
from nexus.modules.tools.deps import get_tool_registry, get_tool_service
from nexus.modules.tools.registry import ToolRegistry
from nexus.modules.tools.service import ToolExecutionService
from nexus.shared.db.session import get_db_session


@lru_cache
def get_checkpointer() -> Any:
    """Swap for AsyncPostgresSaver in production after running checkpointer setup."""
    return MemorySaver()


def get_agent_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AgentRepository:
    return AgentRepository(session)


def get_agent_service(
    repo: Annotated[AgentRepository, Depends(get_agent_repository)],
    model_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
    tool_service: Annotated[ToolExecutionService, Depends(get_tool_service)],
    tool_registry: Annotated[ToolRegistry, Depends(get_tool_registry)],
    rag_service: Annotated[RagService, Depends(get_rag_service)],
    observability: Annotated[ObservabilityService, Depends(get_observability_service)],
    checkpointer: Annotated[Any, Depends(get_checkpointer)],
) -> AgentService:
    return AgentService(
        repo=repo,
        model_service=model_service,
        tool_service=tool_service,
        tool_registry=tool_registry,
        rag_service=rag_service,
        observability=observability,
        checkpointer=checkpointer,
    )