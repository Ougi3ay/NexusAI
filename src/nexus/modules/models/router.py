from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.models.deps import get_model_cipher, get_model_execution_service
from nexus.modules.models.repository import ModelRepository
from nexus.modules.models.schemas import (
    CompletionRequest,
    CompletionResult,
    ModelRegisterRequest,
    ModelResponse,
    ModelUpdateRequest,
    ProviderCreateRequest,
    ProviderResponse,
)
from nexus.modules.models.service import (
    AllModelsFailedError,
    ModelAuthError,
    ModelConflictError,
    ModelExecutionService,
    ModelNotFoundError,
    ProviderConfigError,
    StreamEvent,
)
from nexus.shared.db.session import get_session_factory

router = APIRouter(prefix="/api/v1/models", tags=["models"])


def _format_sse(event_name: str, data: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, default=str)}\n\n"


def _serialize_stream_event(event: StreamEvent) -> str:
    payload = {
        "kind": event.kind,
        "model_id": str(event.model_id) if event.model_id else None,
        "model_identifier": event.model_identifier,
        "used_fallback": event.used_fallback,
        **event.payload,
    }
    return _format_sse(event.kind, payload)


@router.post("/complete", response_model=CompletionResult)
async def complete_model(
    body: CompletionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    execution_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
) -> CompletionResult:
    """Execute a non-streaming completion with fallback, retries, and usage logging."""
    try:
        return await execution_service.complete(user_id=current_user.id, req=body)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (ModelAuthError, ProviderConfigError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except AllModelsFailedError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/stream")
async def stream_model(
    body: CompletionRequest,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> StreamingResponse:
    """Stream normalized SSE events using a stream-scoped DB session after auth."""
    user_id: uuid.UUID = current_user.id
    cipher = get_model_cipher()
    session_factory = get_session_factory()

    async def event_generator() -> AsyncIterator[str]:
        stream_error: str | None = None
        async with session_factory() as stream_session:
            try:
                repo = ModelRepository(stream_session)
                execution_service = ModelExecutionService(repo=repo, cipher=cipher)

                async for event in execution_service.stream_complete(user_id=user_id, req=body):
                    if await request.is_disconnected():
                        break
                    yield _serialize_stream_event(event)

                await stream_session.commit()
            except ModelNotFoundError as exc:
                await stream_session.rollback()
                stream_error = str(exc)
                yield _format_sse("error", {"code": "model_not_found", "message": stream_error})
            except (ModelAuthError, ProviderConfigError) as exc:
                await stream_session.rollback()
                stream_error = str(exc)
                yield _format_sse("error", {"code": "auth_or_config", "message": stream_error})
            except AllModelsFailedError as exc:
                await stream_session.rollback()
                stream_error = str(exc)
                yield _format_sse("error", {"code": "upstream_failed", "message": stream_error})
            except Exception as exc:
                await stream_session.rollback()
                stream_error = str(exc)
                yield _format_sse("error", {"code": "internal_error", "message": stream_error})

        if stream_error is None:
            yield _format_sse("done", {"status": "completed"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/providers", response_model=list[ProviderResponse])
async def list_providers_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    execution_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
    include_inactive: bool = True,
) -> list[ProviderResponse]:
    return await execution_service.list_providers(
        current_user.id,
        include_inactive=include_inactive,
    )


@router.post("/providers", response_model=ProviderResponse, status_code=status.HTTP_201_CREATED)
async def create_provider_endpoint(
    body: ProviderCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    execution_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
) -> ProviderResponse:
    try:
        return await execution_service.create_provider(current_user.id, body)
    except ModelConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ProviderConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/providers/{provider_id}/health", response_model=ProviderResponse)
async def check_provider_health_endpoint(
    provider_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    execution_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
) -> ProviderResponse:
    try:
        return await execution_service.check_provider_health(current_user.id, provider_id)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("", response_model=list[ModelResponse])
async def list_models_endpoint(
    current_user: Annotated[User, Depends(get_current_user)],
    execution_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
    include_inactive: bool = True,
) -> list[ModelResponse]:
    return await execution_service.list_models(
        current_user.id,
        include_inactive=include_inactive,
    )


@router.post("", response_model=ModelResponse, status_code=status.HTTP_201_CREATED)
async def register_model_endpoint(
    body: ModelRegisterRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    execution_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
) -> ModelResponse:
    try:
        return await execution_service.register_model(current_user.id, body)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ModelConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/{model_id}", response_model=ModelResponse)
async def update_model_endpoint(
    model_id: uuid.UUID,
    body: ModelUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    execution_service: Annotated[ModelExecutionService, Depends(get_model_execution_service)],
) -> ModelResponse:
    try:
        return await execution_service.update_model(current_user.id, model_id, body)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc