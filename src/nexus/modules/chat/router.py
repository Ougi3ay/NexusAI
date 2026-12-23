from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from nexus.modules.agent.deps import get_agent_service
from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.chat.deps import get_chat_service
from nexus.modules.chat.repository import ChatRepository
from nexus.modules.chat.schemas import (
    ConversationDetailResponse,
    ConversationResponse,
    CreateConversationRequest,
    ResumeChatRequest,
    SendMessageRequest,
    SendMessageResponse,
)
from nexus.modules.chat.service import ChatService, ConversationNotFoundError, _format_sse
from nexus.modules.models.deps import get_model_cipher, get_model_execution_service
from nexus.modules.models.repository import ModelRepository
from nexus.modules.models.service import ModelExecutionService
from nexus.shared.db.session import get_session_factory

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


@router.post(
    "/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    body: CreateConversationRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ConversationResponse:
    return await service.create_conversation(
        user_id=current_user.id,
        title=body.title,
        model_id=body.model_id,
    )


@router.get("/conversations", response_model=list[ConversationResponse])
async def list_conversations(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> list[ConversationResponse]:
    return await service.list_conversations(current_user.id)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse)
async def get_conversation(
    conversation_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> ConversationDetailResponse:
    try:
        return await service.get_conversation(current_user.id, conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> None:
    deleted = await service.delete_conversation(current_user.id, conversation_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")


@router.post("/conversations/{conversation_id}/messages", response_model=SendMessageResponse)
async def send_message(
    conversation_id: uuid.UUID,
    body: SendMessageRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> SendMessageResponse:
    try:
        return await service.send_message(
            user_id=current_user.id,
            conversation_id=conversation_id,
            req=body,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/conversations/{conversation_id}/resume", response_model=SendMessageResponse)
async def resume_conversation(
    conversation_id: uuid.UUID,
    body: ResumeChatRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ChatService, Depends(get_chat_service)],
) -> SendMessageResponse:
    try:
        return await service.resume_message(
            user_id=current_user.id,
            conversation_id=conversation_id,
            req=body,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/conversations/{conversation_id}/stream")
async def stream_conversation(
    conversation_id: uuid.UUID,
    body: SendMessageRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> StreamingResponse:
    user_id = current_user.id
    cipher = get_model_cipher()
    session_factory = get_session_factory()

    async def event_generator() -> AsyncIterator[str]:
        async with session_factory() as stream_session:
            try:
                chat_repo = ChatRepository(stream_session)
                model_service = ModelExecutionService(
                    repo=ModelRepository(stream_session),
                    cipher=cipher,
                )
                # Minimal dummy agent_service only used for non-stream calls; stream uses model_service.
                service = ChatService(
                    repo=chat_repo,
                    agent_service=None,  # type: ignore[arg-type]
                    model_service=model_service,
                )
                async for chunk in service.stream_message(
                    user_id=user_id,
                    conversation_id=conversation_id,
                    req=body,
                ):
                    if await request.is_disconnected():
                        break
                    yield chunk
                await stream_session.commit()
            except Exception as exc:
                await stream_session.rollback()
                yield _format_sse("error", {"code": "internal_error", "message": str(exc)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )