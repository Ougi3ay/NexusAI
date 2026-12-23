from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.agent.deps import get_agent_service
from nexus.modules.agent.service import AgentService
from nexus.modules.chat.repository import ChatRepository
from nexus.modules.chat.service import ChatService
from nexus.modules.models.deps import get_model_execution_service
from nexus.modules.models.service import ModelExecutionService
from nexus.shared.db.session import get_db_session


def get_chat_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ChatRepository:
    return ChatRepository(session)


def get_chat_service(
    repo: Annotated[ChatRepository, Depends(get_chat_repository)],
    agent_service: Annotated[AgentService, Depends(get_agent_service)],
    model_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
) -> ChatService:
    return ChatService(
        repo=repo,
        agent_service=agent_service,
        model_service=model_service,
    )