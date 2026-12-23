from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from nexus.modules.models.models import LLMModel, LLMProvider, LLMUsageLog


class ModelRepository:
    """Data-access layer for LLM providers, models, and usage logs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_providers(
        self,
        user_id: uuid.UUID,
        *,
        include_inactive: bool = False,
    ) -> list[LLMProvider]:
        stmt = (
            select(LLMProvider)
            .where(or_(LLMProvider.user_id == user_id, LLMProvider.user_id.is_(None)))
            .order_by(LLMProvider.user_id.is_(None).asc(), LLMProvider.name.asc())
        )
        if not include_inactive:
            stmt = stmt.where(LLMProvider.is_active.is_(True))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def list_models(
        self,
        user_id: uuid.UUID,
        *,
        include_inactive: bool = False,
    ) -> list[LLMModel]:
        stmt = (
            select(LLMModel)
            .join(LLMProvider, LLMModel.provider_id == LLMProvider.id)
            .options(selectinload(LLMModel.provider))
            .where(or_(LLMProvider.user_id == user_id, LLMProvider.user_id.is_(None)))
            .order_by(LLMProvider.user_id.is_(None).asc(), LLMModel.display_name.asc())
        )
        if not include_inactive:
            stmt = stmt.where(LLMModel.is_active.is_(True), LLMProvider.is_active.is_(True))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_provider(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        base_url: str | None = None,
        encrypted_api_key: bytes | None = None,
        is_active: bool = True,
    ) -> LLMProvider:
        provider = LLMProvider(
            user_id=user_id,
            name=name,
            base_url=base_url,
            encrypted_api_key=encrypted_api_key,
            is_active=is_active,
            is_healthy=True,
        )
        self.session.add(provider)
        await self.session.flush()
        return provider

    async def register_model(
        self,
        *,
        provider_id: uuid.UUID,
        model_identifier: str,
        display_name: str,
        capabilities: dict[str, object] | None = None,
        input_cost_per_1k: Decimal = Decimal("0"),
        output_cost_per_1k: Decimal = Decimal("0"),
        fallback_model_id: uuid.UUID | None = None,
        is_active: bool = True,
    ) -> LLMModel:
        model = LLMModel(
            provider_id=provider_id,
            model_identifier=model_identifier,
            display_name=display_name,
            capabilities=capabilities or {},
            input_cost_per_1k=input_cost_per_1k,
            output_cost_per_1k=output_cost_per_1k,
            fallback_model_id=fallback_model_id,
            is_active=is_active,
        )
        self.session.add(model)
        await self.session.flush()
        return model

    async def mark_provider_health(
        self,
        provider_id: uuid.UUID,
        *,
        is_healthy: bool,
        checked_at: datetime,
    ) -> None:
        provider = await self.session.get(LLMProvider, provider_id)
        if provider is None:
            return
        provider.is_healthy = is_healthy
        provider.last_health_check = checked_at
        await self.session.flush()

    async def resolve_model(
        self,
        user_id: uuid.UUID,
        *,
        model_id: uuid.UUID | None = None,
        model_identifier: str | None = None,
    ) -> LLMModel | None:
        stmt = (
            select(LLMModel)
            .join(LLMProvider, LLMModel.provider_id == LLMProvider.id)
            .options(selectinload(LLMModel.provider))
            .where(
                LLMModel.is_active.is_(True),
                LLMProvider.is_active.is_(True),
                or_(LLMProvider.user_id == user_id, LLMProvider.user_id.is_(None)),
            )
        )
        if model_id is not None:
            stmt = stmt.where(LLMModel.id == model_id)
        elif model_identifier:
            stmt = stmt.where(LLMModel.model_identifier == model_identifier)
        else:
            raise ValueError("Provide either model_id or model_identifier")

        stmt = stmt.order_by(LLMProvider.user_id.is_(None).asc(), LLMModel.created_at.desc())
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def create_usage_log(
        self,
        *,
        user_id: uuid.UUID,
        model_id: uuid.UUID | None,
        provider_name: str,
        model_identifier: str,
        used_fallback: bool,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        cost_usd: Decimal,
    ) -> LLMUsageLog:
        log = LLMUsageLog(
            user_id=user_id,
            model_id=model_id,
            provider_name=provider_name,
            model_identifier=model_identifier,
            used_fallback=used_fallback,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_usd=cost_usd,
        )
        self.session.add(log)
        await self.session.flush()
        return log

    async def get_provider(
        self,
        user_id: uuid.UUID,
        provider_id: uuid.UUID,
    ) -> LLMProvider | None:
        stmt = select(LLMProvider).where(
            LLMProvider.id == provider_id,
            or_(LLMProvider.user_id == user_id, LLMProvider.user_id.is_(None)),
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_model(
        self,
        user_id: uuid.UUID,
        model_id: uuid.UUID,
    ) -> LLMModel | None:
        stmt = (
            select(LLMModel)
            .join(LLMProvider, LLMModel.provider_id == LLMProvider.id)
            .options(selectinload(LLMModel.provider))
            .where(
                LLMModel.id == model_id,
                or_(LLMProvider.user_id == user_id, LLMProvider.user_id.is_(None)),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def update_model(
        self,
        model: LLMModel,
        *,
        display_name: str | None = None,
        capabilities: dict[str, object] | None = None,
        input_cost_per_1k: Decimal | None = None,
        output_cost_per_1k: Decimal | None = None,
        fallback_model_id: uuid.UUID | None = None,
        clear_fallback: bool = False,
        is_active: bool | None = None,
    ) -> LLMModel:
        if display_name is not None:
            model.display_name = display_name
        if capabilities is not None:
            model.capabilities = capabilities
        if input_cost_per_1k is not None:
            model.input_cost_per_1k = input_cost_per_1k
        if output_cost_per_1k is not None:
            model.output_cost_per_1k = output_cost_per_1k
        if clear_fallback:
            model.fallback_model_id = None
        elif fallback_model_id is not None:
            model.fallback_model_id = fallback_model_id
        if is_active is not None:
            model.is_active = is_active
        await self.session.flush()
        return model