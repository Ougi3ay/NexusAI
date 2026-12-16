import asyncio
from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any
from uuid import UUID

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from nexus.core.domain.llm import (
    ChatTurn,
    CompletionRequest,
    CompletionResult,
    ProviderType,
    UsageSummary,
)
from nexus.core.security import decrypt_secret
from nexus.infrastructure.db.models import LLMModel, LLMProvider, LLMUsageLog
from nexus.infrastructure.llm.factory import build_chat_model


class ModelNotFoundError(LookupError):
    """Raised when no active target model can be resolved."""


class ProviderExecutionError(RuntimeError):
    """Raised when primary and fallback model invocations both fail."""


def _to_langchain_messages(turns: list[ChatTurn]) -> list[BaseMessage]:
    converted: list[BaseMessage] = []
    for turn in turns:
        match turn.role:
            case "system":
                converted.append(SystemMessage(content=turn.content))
            case "user":
                converted.append(HumanMessage(content=turn.content))
            case "assistant":
                converted.append(AIMessage(content=turn.content))
            case "tool":
                converted.append(ToolMessage(content=turn.content, tool_call_id="tool_turn"))
    return converted


def _calculate_cost(
    prompt_tokens: int,
    completion_tokens: int,
    input_cost_per_1k: Decimal,
    output_cost_per_1k: Decimal,
) -> Decimal:
    prompt_cost = (Decimal(prompt_tokens) / Decimal(1000)) * input_cost_per_1k
    completion_cost = (Decimal(completion_tokens) / Decimal(1000)) * output_cost_per_1k
    return (prompt_cost + completion_cost).quantize(Decimal("0.000001"))


def _extract_usage(message: Any) -> tuple[int, int]:
    usage_meta = getattr(message, "usage_metadata", None) or {}
    if isinstance(usage_meta, dict) and usage_meta:
        in_tok = int(usage_meta.get("input_tokens", 0) or 0)
        out_tok = int(usage_meta.get("output_tokens", 0) or 0)
        return in_tok, out_tok

    resp_meta = getattr(message, "response_metadata", None) or {}
    token_usage = resp_meta.get("token_usage") or resp_meta.get("usage") or {}
    in_tok = int(token_usage.get("prompt_tokens", 0) or token_usage.get("input_tokens", 0) or 0)
    out_tok = int(
        token_usage.get("completion_tokens", 0) or token_usage.get("output_tokens", 0) or 0
    )
    return in_tok, out_tok


class ModelRouter:
    """Provider-agnostic LLM execution router supporting fallback, streaming, and cost tracking."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _resolve_model(
        self,
        *,
        user_id: UUID,
        model_id: UUID | None,
        model_identifier: str | None,
    ) -> LLMModel:
        stmt = (
            select(LLMModel)
            .join(LLMProvider)
            .options(selectinload(LLMModel.provider), selectinload(LLMModel.fallback_model))
            .where(
                LLMModel.is_active.is_(True),
                LLMProvider.is_active.is_(True),
                (LLMProvider.user_id == user_id) | (LLMProvider.user_id.is_(None)),
            )
        )
        if model_id is not None:
            stmt = stmt.where(LLMModel.id == model_id)
        elif model_identifier is not None:
            stmt = stmt.where(LLMModel.model_identifier == model_identifier)

        result = await self._session.execute(stmt.limit(1))
        model = result.scalar_one_or_none()
        if model is None:
            raise ModelNotFoundError("Requested or active LLM model not found")
        return model

    def _resolve_api_key(self, provider: LLMProvider) -> str | None:
        if provider.encrypted_api_key is None:
            return None
        return decrypt_secret(provider.encrypted_api_key)

    async def _invoke_once(
        self,
        *,
        model_record: LLMModel,
        request: CompletionRequest,
        streaming: bool,
    ) -> Any:
        provider = model_record.provider
        api_key = self._resolve_api_key(provider)
        chat_model = build_chat_model(
            provider=ProviderType(provider.name),
            model_identifier=model_record.model_identifier,
            api_key=api_key,
            base_url=provider.base_url,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            timeout_seconds=request.timeout_seconds,
            max_retries=request.max_retries,
            streaming=streaming,
        )
        lc_messages = _to_langchain_messages(request.messages)
        attempts = request.max_retries + 1
        last_exc: Exception | None = None

        for attempt in range(attempts):
            try:
                return await asyncio.wait_for(
                    chat_model.ainvoke(lc_messages),
                    timeout=request.timeout_seconds,
                )
            except Exception as exc:
                last_exc = exc
                if attempt < attempts - 1:
                    await asyncio.sleep(0.25 * (2**attempt))

        assert last_exc is not None
        raise last_exc

    async def complete(self, *, user_id: UUID, request: CompletionRequest) -> CompletionResult:
        """Execute a completion with automatic fallback to fallback_model_id on failure."""
        primary = await self._resolve_model(
            user_id=user_id,
            model_id=request.model_id,
            model_identifier=request.model_identifier,
        )
        used_fallback = False
        active_model = primary

        try:
            response = await self._invoke_once(
                model_record=primary,
                request=request,
                streaming=False,
            )
        except Exception as primary_exc:
            if primary.fallback_model is None or not primary.fallback_model.is_active:
                raise ProviderExecutionError(
                    "Primary model failed and no fallback is available"
                ) from primary_exc
            fallback = await self._resolve_model(
                user_id=user_id,
                model_id=primary.fallback_model.id,
                model_identifier=None,
            )
            try:
                response = await self._invoke_once(
                    model_record=fallback,
                    request=request,
                    streaming=False,
                )
                active_model = fallback
                used_fallback = True
            except Exception as fallback_exc:
                raise ProviderExecutionError(
                    "Both primary and fallback models failed"
                ) from fallback_exc

        prompt_tokens, completion_tokens = _extract_usage(response)
        total_tokens = prompt_tokens + completion_tokens
        cost_usd = _calculate_cost(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            input_cost_per_1k=active_model.input_cost_per_1k,
            output_cost_per_1k=active_model.output_cost_per_1k,
        )

        usage_log = LLMUsageLog(
            user_id=user_id,
            model_id=active_model.id,
            provider_name=active_model.provider.name,
            model_identifier=active_model.model_identifier,
            used_fallback=used_fallback,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_usd=cost_usd,
        )
        self._session.add(usage_log)
        await self._session.flush()

        content = response.content if isinstance(response.content, str) else str(response.content)
        return CompletionResult(
            content=content,
            provider=ProviderType(active_model.provider.name),
            model_identifier=active_model.model_identifier,
            model_id=active_model.id,
            used_fallback=used_fallback,
            usage=UsageSummary(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                cost_usd=cost_usd,
            ),
        )

    async def stream_complete(
        self, *, user_id: UUID, request: CompletionRequest
    ) -> AsyncIterator[str]:
        """Stream text chunks asynchronously from the resolved model."""
        model_record = await self._resolve_model(
            user_id=user_id,
            model_id=request.model_id,
            model_identifier=request.model_identifier,
        )
        chat_model = build_chat_model(
            provider=ProviderType(model_record.provider.name),
            model_identifier=model_record.model_identifier,
            api_key=self._resolve_api_key(model_record.provider),
            base_url=model_record.provider.base_url,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            timeout_seconds=request.timeout_seconds,
            max_retries=request.max_retries,
            streaming=True,
        )
        lc_messages = _to_langchain_messages(request.messages)
        async for chunk in chat_model.astream(lc_messages):
            text = chunk.content if isinstance(chunk.content, str) else str(chunk.content)
            if text:
                yield text
