from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from nexus.modules.agent.deps import get_agent_service
from nexus.modules.agent.schemas import (
    AgentResumeRequest,
    AgentRunRequest,
    AgentRunResponse,
)
from nexus.modules.agent.service import AgentRunNotFoundError, AgentService
from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])


@router.post("/run", response_model=AgentRunResponse)
async def run_agent(
    body: AgentRunRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AgentService, Depends(get_agent_service)],
) -> AgentRunResponse:
    return await service.run(user_id=current_user.id, req=body)


@router.post("/resume", response_model=AgentRunResponse)
async def resume_agent(
    body: AgentResumeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AgentService, Depends(get_agent_service)],
) -> AgentRunResponse:
    try:
        return await service.resume(user_id=current_user.id, req=body)
    except AgentRunNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc