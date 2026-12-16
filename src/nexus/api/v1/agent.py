from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.v1.auth import get_current_user
from nexus.core.domain.agent import (
    AgentResumeRequest,
    AgentRunRequest,
    AgentRunStatus,
)
from nexus.infrastructure.db.models import User
from nexus.infrastructure.db.session import get_db_session
from nexus.services.agent_orchestrator import AgentOrchestrator
from nexus.services.model_router import ModelNotFoundError, ProviderExecutionError

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/run", response_model=AgentRunStatus)
async def run_agent(
    payload: AgentRunRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AgentRunStatus:
    orchestrator = AgentOrchestrator(session)
    try:
        return await orchestrator.run(user_id=current_user.id, request=payload)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderExecutionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/resume", response_model=AgentRunStatus)
async def resume_agent(
    payload: AgentResumeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AgentRunStatus:
    orchestrator = AgentOrchestrator(session)
    try:
        return await orchestrator.resume(user_id=current_user.id, request=payload)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderExecutionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
