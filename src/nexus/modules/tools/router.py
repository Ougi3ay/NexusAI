from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.tools.registry import ToolNotFoundError, ToolRegistry
from nexus.modules.tools.schemas import (
    ToolExecutionRequest,
    ToolExecutionResult,
    ToolMetadata,
)
from nexus.shared.db.session import get_db_session

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("", response_model=list[ToolMetadata])
async def list_registered_tools(
    _current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[ToolMetadata]:
    registry = ToolRegistry(session)
    return registry.list_tools()


@router.post("/execute", response_model=ToolExecutionResult)
async def execute_tool(
    payload: ToolExecutionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ToolExecutionResult:
    registry = ToolRegistry(session)
    try:
        return await registry.execute(user=current_user, request=payload)
    except ToolNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
