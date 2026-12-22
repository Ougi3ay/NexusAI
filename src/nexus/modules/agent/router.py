import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.agent.orchestrator import AgentOrchestrator
from nexus.modules.agent.schemas import (
    AgentResumeRequest,
    AgentRunRequest,
    AgentRunStatus,
)
from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.models.service import ModelNotFoundError, ProviderExecutionError
from nexus.shared.db.session import get_db_session

router = APIRouter(prefix="/agent", tags=["agent"])


def _format_sse(payload: dict[str, object]) -> str:
    return f"data: {json.dumps(payload, default=str)}\n\n"


def _status_to_sse_payload(result: AgentRunStatus) -> dict[str, object]:
    """Normalize AgentRunStatus fields into the SSE frame shape expected by chat.ts."""
    dumped = result.model_dump(mode="json")
    reply = dumped.get("response") or ""
    pending_interrupt = dumped.get("interrupt_payload")

    payload: dict[str, object] = {
        "thread_id": dumped.get("thread_id"),
        "status": dumped.get("status"),
    }
    if dumped.get("error"):
        payload["error"] = dumped["error"]
    if reply:
        payload["delta"] = reply
    if pending_interrupt:
        payload["pending_interrupt"] = pending_interrupt
    return payload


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


@router.post("/stream")
async def stream_agent(
    payload: AgentRunRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> StreamingResponse:
    orchestrator = AgentOrchestrator(session)

    async def _event_stream() -> AsyncIterator[str]:
        yield _format_sse({"thread_id": payload.thread_id})
        try:
            async for event in orchestrator.stream_run(user_id=current_user.id, request=payload):
                yield _format_sse(_status_to_sse_payload(event))
        except Exception as exc:
            yield _format_sse({"thread_id": payload.thread_id, "error": str(exc)})
        finally:
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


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
