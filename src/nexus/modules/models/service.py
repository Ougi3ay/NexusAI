from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Any
from uuid import UUID

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.models.factory import UnsupportedProviderError, build_chat_model
from nexus.modules.models.models import LLMModel, LLMProvider, LLMUsageLog
from nexus.modules.models.schemas import (
    ChatTurn,
    CompletionRequest,
    CompletionResult,
    ProviderType,
    UsageSummary,
)
from nexus.shared.security.crypto import decrypt_secret

_ZERO = Decimal("0")
_THOUSAND = Decimal("1000")


class ModelNotFoundError(LookupError):
    """Raised when a requested model or fallback target cannot be resolved."""


class ProviderExecutionError(RuntimeError):
    """Raised when the underlying provider fails to complete or stream a request."""


def _to_langchain_messages(turns: list[ChatTurn]) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for turn in turns:
        match turn.role:
            case "system":
                messages.append(SystemMessage(content=turn.content))
            case "assistant":
                messages.append(AIMessage(content=turn.content))
            case "tool":
                messages.append(ToolMessage(content=turn.content, tool_call_id="tool"))
            case _:
                messages.append(HumanMessage(content=turn.content))
    return messages


def _extract_text_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and "text" in block:
                parts.append(str(block["text"]))
        return "".join(parts)
    return str(content) if content is not None else ""


def _extract_usage(response: Any, messages: list[ChatTurn], answer_text: str) -> tuple[int, int]:
    usage_meta = getattr(response, "usage_metadata", None)
    if isinstance(usage_meta, dict):
        prompt_tokens = int(usage_meta.get("input_tokens") or 0)
        completion_tokens = int(usage_meta.get("output_tokens") or 0)
        if prompt_tokens or completion_tokens:
            return prompt_tokens, completion_tokens

    response_meta = getattr(response, "response_metadata", None)
    if isinstance(response_meta, dict):
        token_usage = response_meta.get("token_usage") or response_meta.get("usage")
        if isinstance(token_usage, dict):
            prompt_tokens = int(
                token_usage.get("prompt_tokens") or token_usage.get("input_tokens") or 0
            )
            completion_tokens = int(
                token_usage.get("completion_tokens") or token_usage.get("output_tokens") or 0
            )
            if prompt_tokens or completion_tokens:
                return prompt_tokens, completion_tokens

    # Deterministic fallback estimate when a provider omits token counts.
    prompt_chars = sum(len(m.content) for m in messages)
    return max(1, prompt_chars // 4), max(1, len(answer_text) // 4)


def _calculate_cost_usd(
    *,
    model: LLMModel,
    prompt_tokens: int,
    completion_tokens: int,
) -> Decimal:
    input_cost = (Decimal(prompt_tokens) / _THOUSAND) * model.input_cost_per_1k
    output_cost = (Decimal(completion_tokens) / _THOUSAND) * model.output_cost_per_1k
    return (input_cost + output_cost).quantize(Decimal("0.000001"))


class ModelRouter:
    """Resolves models, executes completions/streams with fallback, and records LLMUsageLog."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _owner_filter(self, user_id: UUID) -> ColumnElement[bool]:
        return or_(LLMProvider.user_id == user_id, LLMProvider.user_id.is_(None))

    async def _resolve_model_and_provider(
        self,
        *,
        user_id: UUID,
        model_id: UUID | None,
        model_identifier: str | None,
    ) -> tuple[LLMModel, LLMProvider]:
        base_stmt = (
            select(LLMModel, LLMProvider)
            .join(LLMProvider, LLMModel.provider_id == LLMProvider.id)
            .where(
                self._owner_filter(user_id),
                LLMModel.is_active.is_(True),
                LLMProvider.is_active.is_(True),
            )
        )

        if model_id is not None:
            stmt = base_stmt.where(LLMModel.id == model_id)
        elif model_identifier:
            stmt = (
                base_stmt.where(LLMModel.model_identifier == model_identifier)
                .order_by(LLMProvider.user_id.desc().nullslast(), LLMModel.id.desc())
                .limit(1)
            )
        else:
            stmt = base_stmt.order_by(
                LLMProvider.user_id.desc().nullslast(), LLMModel.id.desc()
            ).limit(1)

        row = (await self._session.execute(stmt)).first()
        if row is None:
            target = str(model_id) if model_id is not None else (model_identifier or "default")
            raise ModelNotFoundError(f"No active model found for '{target}'")

        model, provider = row
        return model, provider

    async def _build_resolution_chain(
        self,
        *,
        user_id: UUID,
        request: CompletionRequest,
    ) -> list[tuple[LLMModel, LLMProvider, bool]]:
        primary_model, primary_provider = await self._resolve_model_and_provider(
            user_id=user_id,
            model_id=request.model_id,
            model_identifier=request.model_identifier,
        )
        chain: list[tuple[LLMModel, LLMProvider, bool]] = [(primary_model, primary_provider, False)]

        seen_ids = {primary_model.id}
        next_fallback_id = primary_model.fallback_model_id
        while next_fallback_id is not None and next_fallback_id not in seen_ids:
            seen_ids.add(next_fallback_id)
            try:
                fb_model, fb_provider = await self._resolve_model_and_provider(
                    user_id=user_id,
                    model_id=next_fallback_id,
                    model_identifier=None,
                )
            except ModelNotFoundError:
                break
            chain.append((fb_model, fb_provider, True))
            next_fallback_id = fb_model.fallback_model_id

        return chain

    async def _record_usage_log(
        self,
        *,
        user_id: UUID,
        model: LLMModel,
        provider: LLMProvider,
        used_fallback: bool,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> UsageSummary:
        total_tokens = prompt_tokens + completion_tokens
        cost_usd = _calculate_cost_usd(
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

        usage_log = LLMUsageLog(
            user_id=user_id,
            model_id=model.id,
            provider_name=provider.name,
            model_identifier=model.model_identifier,
            used_fallback=used_fallback,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_usd=cost_usd,
        )
        self._session.add(usage_log)
        await self._session.flush()

        return UsageSummary(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_usd=cost_usd,
        )

    def _instantiate_adapter(
        self,
        *,
        model: LLMModel,
        provider: LLMProvider,
        request: CompletionRequest,
        streaming: bool,
    ) -> BaseChatModel:
        provider_type = ProviderType(provider.name)
        api_key = decrypt_secret(provider.encrypted_api_key) if provider.encrypted_api_key else None
        return build_chat_model(
            provider=provider_type,
            model_identifier=model.model_identifier,
            api_key=api_key,
            base_url=provider.base_url,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            timeout_seconds=request.timeout_seconds,
            max_retries=request.max_retries,
            streaming=streaming,
        )

    async def complete(self, *, user_id: UUID, request: CompletionRequest) -> CompletionResult:
        chain = await self._build_resolution_chain(user_id=user_id, request=request)
        lc_messages = _to_langchain_messages(request.messages)
        errors: list[str] = []

        for model, provider, used_fallback in chain:
            try:
                adapter = self._instantiate_adapter(
                    model=model,
                    provider=provider,
                    request=request,
                    streaming=False,
                )
                response = await adapter.ainvoke(lc_messages)
                content = _extract_text_content(getattr(response, "content", response))
                prompt_tokens, completion_tokens = _extract_usage(
                    response, request.messages, content
                )
                usage = await self._record_usage_log(
                    user_id=user_id,
                    model=model,
                    provider=provider,
                    used_fallback=used_fallback,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                )
                return CompletionResult(
                    content=content,
                    provider=ProviderType(provider.name),
                    model_identifier=model.model_identifier,
                    model_id=model.id,
                    used_fallback=used_fallback,
                    usage=usage,
                )
            except (UnsupportedProviderError, Exception) as exc:
                errors.append(f"{provider.name}/{model.model_identifier}: {exc}")
                continue

        raise ProviderExecutionError(
            "All candidate models failed during completion: " + "; ".join(errors)
        )

    async def stream_complete(
        self, *, user_id: UUID, request: CompletionRequest
    ) -> AsyncIterator[str]:
        chain = await self._build_resolution_chain(user_id=user_id, request=request)
        lc_messages = _to_langchain_messages(request.messages)
        errors: list[str] = []

        for model, provider, used_fallback in chain:
            chunks: list[str] = []
            emitted_any = False
            try:
                adapter = self._instantiate_adapter(
                    model=model,
                    provider=provider,
                    request=request,
                    streaming=True,
                )
                async for chunk in adapter.astream(lc_messages):
                    piece = _extract_text_content(getattr(chunk, "content", chunk))
                    if not piece:
                        continue
                    chunks.append(piece)
                    emitted_any = True
                    yield piece

                full_text = "".join(chunks)
                prompt_tokens = max(1, sum(len(m.content) for m in request.messages) // 4)
                completion_tokens = max(1, len(full_text) // 4) if full_text else 0
                await self._record_usage_log(
                    user_id=user_id,
                    model=model,
                    provider=provider,
                    used_fallback=used_fallback,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                )
                return
            except (UnsupportedProviderError, Exception) as exc:
                errors.append(f"{provider.name}/{model.model_identifier}: {exc}")
                if emitted_any:
                    # Avoid duplicating partial output across fallback models.
                    raise ProviderExecutionError(
                        f"Stream interrupted after partial output: {exc}"
                    ) from exc
                continue

        raise ProviderExecutionError(
            "All candidate models failed during streaming: " + "; ".join(errors)
        )
