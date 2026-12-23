from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.tools.deps import get_tool_service
from nexus.modules.tools.schemas import ToolCallRequest, ToolCallResult, ToolSpec
from nexus.modules.tools.service import ToolExecutionService

router = APIRouter(prefix="/api/v1/tools", tags=["tools"])


@router.get("", response_model=list[ToolSpec])
async def list_tools(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ToolExecutionService, Depends(get_tool_service)],
) -> list[ToolSpec]:
    _ = current_user
    return service.list_specs()


@router.post("/execute", response_model=ToolCallResult)
async def execute_tool(
    body: ToolCallRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ToolExecutionService, Depends(get_tool_service)],
) -> ToolCallResult:
    return await service.execute(
        user_id=current_user.id,
        name=body.name,
        arguments=body.arguments,
        run_id=body.run_id,
    )