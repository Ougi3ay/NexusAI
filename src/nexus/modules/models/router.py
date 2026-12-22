from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.models.health import check_provider_health
from nexus.modules.models.models import LLMModel, LLMProvider
from nexus.modules.models.schemas import (
    CompletionRequest,
    CompletionResult,
    ModelCapabilities,
    ProviderType,
)
from nexus.modules.models.service import (
    ModelNotFoundError,
    ModelRouter,
    ProviderExecutionError,
)
from nexus.shared.db.session import get_db_session
from nexus.shared.security.crypto import decrypt_secret, encrypt_secret

router = APIRouter(prefix="/models", tags=["models"])


class ProviderCreateRequest(BaseModel):
    name: ProviderType
    base_url: str | None = None
    api_key: str | None = Field(default=None, min_length=1)


class ProviderResponse(BaseModel):
    id: UUID
    name: ProviderType
    base_url: str | None
    is_active: bool
    is_healthy: bool


class ModelRegisterRequest(BaseModel):
    provider_id: UUID
    model_identifier: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    capabilities: ModelCapabilities = Field(default_factory=ModelCapabilities)
    input_cost_per_1k: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    output_cost_per_1k: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    fallback_model_id: UUID | None = None


class ModelResponse(BaseModel):
    id: UUID
    provider_id: UUID
    model_identifier: str
    display_name: str
    capabilities: dict[str, object]
    input_cost_per_1k: Decimal
    output_cost_per_1k: Decimal
    fallback_model_id: UUID | None
    is_active: bool


def _provider_filter(user_id: UUID) -> ColumnElement[bool]:
    return or_(LLMProvider.user_id == user_id, LLMProvider.user_id.is_(None))


@router.post("/providers", response_model=ProviderResponse, status_code=status.HTTP_201_CREATED)
async def create_provider(
    payload: ProviderCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ProviderResponse:
    encrypted_key = encrypt_secret(payload.api_key) if payload.api_key else None
    provider = LLMProvider(
        user_id=current_user.id,
        name=payload.name.value,
        base_url=payload.base_url,
        encrypted_api_key=encrypted_key,
        is_active=True,
        is_healthy=True,
    )
    session.add(provider)
    await session.flush()
    await session.refresh(provider)

    return ProviderResponse(
        id=provider.id,
        name=ProviderType(provider.name),
        base_url=provider.base_url,
        is_active=provider.is_active,
        is_healthy=provider.is_healthy,
    )


@router.post("/providers/{provider_id}/health", response_model=ProviderResponse)
async def run_provider_health_check(
    provider_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ProviderResponse:
    stmt = select(LLMProvider).where(
        LLMProvider.id == provider_id,
        _provider_filter(current_user.id),
    )
    provider = (await session.execute(stmt)).scalar_one_or_none()
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")

    api_key = decrypt_secret(provider.encrypted_api_key) if provider.encrypted_api_key else None
    await check_provider_health(provider, api_key)
    await session.flush()
    await session.refresh(provider)

    return ProviderResponse(
        id=provider.id,
        name=ProviderType(provider.name),
        base_url=provider.base_url,
        is_active=provider.is_active,
        is_healthy=provider.is_healthy,
    )


@router.post("", response_model=ModelResponse, status_code=status.HTTP_201_CREATED)
async def register_model(
    payload: ModelRegisterRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ModelResponse:
    stmt = select(LLMProvider).where(
        LLMProvider.id == payload.provider_id,
        _provider_filter(current_user.id),
    )
    provider = (await session.execute(stmt)).scalar_one_or_none()
    if provider is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Provider not found")

    model = LLMModel(
        provider_id=provider.id,
        model_identifier=payload.model_identifier,
        display_name=payload.display_name,
        capabilities=payload.capabilities.model_dump(),
        input_cost_per_1k=payload.input_cost_per_1k,
        output_cost_per_1k=payload.output_cost_per_1k,
        fallback_model_id=payload.fallback_model_id,
        is_active=True,
    )
    session.add(model)
    await session.flush()
    await session.refresh(model)

    return ModelResponse(
        id=model.id,
        provider_id=model.provider_id,
        model_identifier=model.model_identifier,
        display_name=model.display_name,
        capabilities=model.capabilities,
        input_cost_per_1k=model.input_cost_per_1k,
        output_cost_per_1k=model.output_cost_per_1k,
        fallback_model_id=model.fallback_model_id,
        is_active=model.is_active,
    )


@router.post("/complete", response_model=CompletionResult)
async def complete_chat(
    payload: CompletionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CompletionResult:
    router_service = ModelRouter(session)
    try:
        return await router_service.complete(user_id=current_user.id, request=payload)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProviderExecutionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/stream")
async def stream_chat(
    payload: CompletionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> StreamingResponse:
    router_service = ModelRouter(session)
    try:
        stream = router_service.stream_complete(user_id=current_user.id, request=payload)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    async def _event_generator() -> AsyncIterator[str]:
        async for chunk in stream:
            yield f"data: {chunk}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(_event_generator(), media_type="text/event-stream")


@router.get("/providers", response_model=list[ProviderResponse])
async def list_providers(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[ProviderResponse]:
    stmt = (
        select(LLMProvider).where(_provider_filter(current_user.id)).order_by(LLMProvider.id.desc())
    )
    providers = (await session.execute(stmt)).scalars().all()
    return [
        ProviderResponse(
            id=p.id,
            name=ProviderType(p.name),
            base_url=p.base_url,
            is_active=p.is_active,
            is_healthy=p.is_healthy,
        )
        for p in providers
    ]


@router.get("", response_model=list[ModelResponse])
async def list_models(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[ModelResponse]:
    stmt = (
        select(LLMModel)
        .join(LLMProvider, LLMModel.provider_id == LLMProvider.id)
        .where(_provider_filter(current_user.id))
        .order_by(LLMModel.id.desc())
    )
    models = (await session.execute(stmt)).scalars().all()
    return [
        ModelResponse(
            id=m.id,
            provider_id=m.provider_id,
            model_identifier=m.model_identifier,
            display_name=m.display_name,
            capabilities=m.capabilities,
            input_cost_per_1k=m.input_cost_per_1k,
            output_cost_per_1k=m.output_cost_per_1k,
            fallback_model_id=m.fallback_model_id,
            is_active=m.is_active,
        )
        for m in models
    ]
