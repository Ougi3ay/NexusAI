from typing import Annotated, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.chat.schemas import (
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    ConversationUpdate,
    SendMessageRequest,
    SendMessageResponse,
)
from nexus.modules.chat.service import ConversationNotFoundError, ConversationService
from nexus.modules.models.service import ModelNotFoundError, ProviderExecutionError
from nexus.shared.db.session import get_db_session

router = APIRouter(prefix="/chat/conversations", tags=["conversations"])


def _raise_chat_http_error(exc: Exception) -> NoReturn:
    if isinstance(exc, ConversationNotFoundError | ModelNotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, ProviderExecutionError):
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    raise exc


@router.post("", response_model=ConversationSummary, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ConversationSummary:
    service = ConversationService(session)
    return await service.create_conversation(user_id=current_user.id, payload=payload)


@router.get("", response_model=list[ConversationSummary])
async def list_conversations(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[ConversationSummary]:
    service = ConversationService(session)
    return await service.list_conversations(user_id=current_user.id, limit=limit, offset=offset)


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ConversationDetail:
    service = ConversationService(session)
    try:
        return await service.get_conversation(
            user_id=current_user.id,
            conversation_id=conversation_id,
        )
    except ConversationNotFoundError as exc:
        _raise_chat_http_error(exc)


@router.patch("/{conversation_id}", response_model=ConversationSummary)
async def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ConversationSummary:
    service = ConversationService(session)
    try:
        return await service.update_conversation(
            user_id=current_user.id,
            conversation_id=conversation_id,
            payload=payload,
        )
    except ConversationNotFoundError as exc:
        _raise_chat_http_error(exc)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> None:
    service = ConversationService(session)
    try:
        await service.delete_conversation(
            user_id=current_user.id,
            conversation_id=conversation_id,
        )
    except ConversationNotFoundError as exc:
        _raise_chat_http_error(exc)


@router.post("/{conversation_id}/messages", response_model=SendMessageResponse)
async def send_message(
    conversation_id: UUID,
    payload: SendMessageRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SendMessageResponse:
    service = ConversationService(session)
    try:
        return await service.send_message(
            user_id=current_user.id,
            conversation_id=conversation_id,
            payload=payload,
        )
    except (ConversationNotFoundError, ModelNotFoundError, ProviderExecutionError) as exc:
        _raise_chat_http_error(exc)


@router.post("/{conversation_id}/messages/stream")
async def stream_message(
    conversation_id: UUID,
    payload: SendMessageRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> StreamingResponse:
    service = ConversationService(session)
    try:
        # Validate thread ownership up front before opening SSE response
        await service.get_conversation(user_id=current_user.id, conversation_id=conversation_id)
    except ConversationNotFoundError as exc:
        _raise_chat_http_error(exc)

    stream = service.stream_message(
        user_id=current_user.id,
        conversation_id=conversation_id,
        payload=payload,
    )
    return StreamingResponse(stream, media_type="text/event-stream")
