from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from nexus.modules.models.adapter import (
    AdapterFactory,
    AllModelsFailedError,
    LangChainAdapterFactory,
    ModelAuthError,
    RetryableModelError,
    StreamEvent,
    classify_model_error,
    compute_cost_usd,
    infer_provider_type,
)
from nexus.modules.models.exceptions import ModelNotFoundError, ProviderConfigError
from nexus.modules.models.models import LLMModel, LLMProvider
from nexus.modules.models.repository import ModelRepository
from nexus.modules.models.schemas import (
    CompletionRequest,
    CompletionResult,
    ModelConfig,
    ModelRegisterRequest,
    ModelResponse,
    ModelUpdateRequest,
    ProviderCreateRequest,
    ProviderResponse,
    ProviderType,
    ToolCall,
    UsageSummary,
)
from nexus.modules.observability.service import ObservabilityService, SpanRecorder, log_event
from nexus.modules.tools.registry import ToolRegistry
from nexus.shared.security.fernet import FernetCipher, SecretCipher, SecretDecryptionError


class ModelConflictError(ProviderConfigError):
    """Raised when a provider or model violates a uniqueness constraint."""


@dataclass(slots=True)
class _Candidate:
    model_row: LLMModel
    used_fallback: bool


def _to_provider_response(provider: LLMProvider) -> ProviderResponse:
    return ProviderResponse(
        id=provider.id,
        user_id=provider.user_id,
        name=provider.name,
        base_url=provider.base_url,
        has_api_key=bool(provider.encrypted_api_key),
        is_active=provider.is_active,
        is_healthy=provider.is_healthy,
        last_health_check=provider.last_health_check,
    )


def _to_model_response(model: LLMModel) -> ModelResponse:
    return ModelResponse(
        id=model.id,
        provider_id=model.provider_id,
        provider_name=model.provider.name,
        model_identifier=model.model_identifier,
        display_name=model.display_name,
        capabilities=dict(model.capabilities),
        input_cost_per_1k=model.input_cost_per_1k,
        output_cost_per_1k=model.output_cost_per_1k,
        fallback_model_id=model.fallback_model_id,
        is_active=model.is_active,
    )


class ModelExecutionService:
    """Service layer owning catalog management, model resolution, fallback, retries, and usage."""

    def __init__(
        self,
        repo: ModelRepository,
        cipher: SecretCipher,
        adapter_factory: AdapterFactory | None = None,
        observability: ObservabilityService | None = None,
        tool_registry: ToolRegistry | None = None,
        *,
        max_fallback_hops: int = 2,
        base_backoff_seconds: float = 0.5,
    ) -> None:
        self.repo = repo
        self.cipher = cipher
        self.adapter_factory = adapter_factory or LangChainAdapterFactory()
        self.observability = observability
        self.tool_registry = tool_registry
        self.max_fallback_hops = max_fallback_hops
        self.base_backoff_seconds = base_backoff_seconds

    # ------------------------------------------------------------------
    # Provider & Model Management
    # ------------------------------------------------------------------

    async def list_providers(
        self,
        user_id: uuid.UUID,
        *,
        include_inactive: bool = True,
    ) -> list[ProviderResponse]:
        providers = await self.repo.list_providers(user_id, include_inactive=include_inactive)
        return [_to_provider_response(p) for p in providers]

    async def create_provider(
        self,
        user_id: uuid.UUID,
        req: ProviderCreateRequest,
    ) -> ProviderResponse:
        encrypted_key: bytes | None = None
        if req.api_key:
            try:
                encrypted_key = self.cipher.encrypt(req.api_key)
            except Exception as exc:
                raise ProviderConfigError(f"Failed to encrypt provider API key: {exc}") from exc

        try:
            provider = await self.repo.create_provider(
                user_id,
                name=req.name.value,
                base_url=req.base_url,
                encrypted_api_key=encrypted_key,
                is_active=req.is_active,
            )
            await self.repo.session.commit()
        except IntegrityError as exc:
            await self.repo.session.rollback()
            raise ModelConflictError(
                f"Provider '{req.name.value}' already exists for this user"
            ) from exc

        await self.repo.session.refresh(provider)
        log_event(
            "model.provider.created",
            user_id=str(user_id),
            provider_id=str(provider.id),
            provider_name=provider.name,
        )
        return _to_provider_response(provider)

    async def check_provider_health(
        self,
        user_id: uuid.UUID,
        provider_id: uuid.UUID,
    ) -> ProviderResponse:
        provider = await self.repo.get_provider(user_id, provider_id)
        if provider is None:
            raise ModelNotFoundError("Provider not found")

        checked_at = datetime.now(UTC)
        is_healthy = bool(
            provider.is_active and (provider.encrypted_api_key or provider.name == "ollama")
        )
        await self.repo.mark_provider_health(
            provider.id,
            is_healthy=is_healthy,
            checked_at=checked_at,
        )
        await self.repo.session.commit()
        await self.repo.session.refresh(provider)
        return _to_provider_response(provider)

    async def list_models(
        self,
        user_id: uuid.UUID,
        *,
        include_inactive: bool = True,
    ) -> list[ModelResponse]:
        models = await self.repo.list_models(user_id, include_inactive=include_inactive)
        return [_to_model_response(m) for m in models]

    async def register_model(
        self,
        user_id: uuid.UUID,
        req: ModelRegisterRequest,
    ) -> ModelResponse:
        provider = await self.repo.get_provider(user_id, req.provider_id)
        if provider is None:
            raise ModelNotFoundError("Provider not found")

        if req.fallback_model_id is not None:
            fallback = await self.repo.get_model(user_id, req.fallback_model_id)
            if fallback is None:
                raise ModelNotFoundError("Fallback model not found")

        try:
            model = await self.repo.register_model(
                provider_id=provider.id,
                model_identifier=req.model_identifier,
                display_name=req.display_name,
                capabilities=req.capabilities,
                input_cost_per_1k=req.input_cost_per_1k,
                output_cost_per_1k=req.output_cost_per_1k,
                fallback_model_id=req.fallback_model_id,
                is_active=req.is_active,
            )
            await self.repo.session.commit()
        except IntegrityError as exc:
            await self.repo.session.rollback()
            raise ModelConflictError(
                "Model identifier already registered for this provider"
            ) from exc

        loaded = await self.repo.get_model(user_id, model.id)
        if loaded is None:
            raise ModelNotFoundError("Registered model not found after save")
        log_event(
            "model.registered",
            user_id=str(user_id),
            model_id=str(loaded.id),
            provider_id=str(loaded.provider_id),
            model_identifier=loaded.model_identifier,
        )
        return _to_model_response(loaded)

    async def update_model(
        self,
        user_id: uuid.UUID,
        model_id: uuid.UUID,
        req: ModelUpdateRequest,
    ) -> ModelResponse:
        model = await self.repo.get_model(user_id, model_id)
        if model is None:
            raise ModelNotFoundError("Model not found")

        fields_set = req.model_fields_set
        clear_fallback = "fallback_model_id" in fields_set and req.fallback_model_id is None
        if req.fallback_model_id is not None:
            fallback = await self.repo.get_model(user_id, req.fallback_model_id)
            if fallback is None:
                raise ModelNotFoundError("Fallback model not found")

        await self.repo.update_model(
            model,
            display_name=req.display_name,
            capabilities=req.capabilities,
            input_cost_per_1k=req.input_cost_per_1k,
            output_cost_per_1k=req.output_cost_per_1k,
            fallback_model_id=req.fallback_model_id,
            clear_fallback=clear_fallback,
            is_active=req.is_active,
        )
        await self.repo.session.commit()

        loaded = await self.repo.get_model(user_id, model.id)
        if loaded is None:
            raise ModelNotFoundError("Updated model not found")
        return _to_model_response(loaded)

    # ------------------------------------------------------------------
    # Execution, Fallback, Retries & Streaming
    # ------------------------------------------------------------------

    @asynccontextmanager
    async def _llm_span(
        self,
        *,
        run_id: uuid.UUID | None,
        model_row: LLMModel,
        used_fallback: bool,
        attempt: int,
        streaming: bool,
    ) -> AsyncGenerator[SpanRecorder | None]:
        if self.observability is None or run_id is None:
            yield None
            return

        async with self.observability.span(
            run_id=run_id,
            kind="llm",
            name=f"llm.{'stream' if streaming else 'complete'}",
            attributes={
                "model_id": str(model_row.id),
                "provider_id": str(model_row.provider_id),
                "provider_name": model_row.provider.name,
                "model_identifier": model_row.model_identifier,
                "used_fallback": used_fallback,
                "attempt": attempt,
            },
        ) as recorder:
            yield recorder

    def _resolve_request_with_tools(
        self,
        req: CompletionRequest,
        *,
        tool_names: list[str] | None = None,
        auto_bind_tools: bool = False,
    ) -> CompletionRequest:
        if req.tools or not auto_bind_tools or self.tool_registry is None:
            return req
        schemas = self.tool_registry.export_openai_schemas(tool_names)
        return req.model_copy(update={"tools": schemas})

    async def _resolve_model(
        self,
        user_id: uuid.UUID,
        *,
        model_id: uuid.UUID | None = None,
        model_identifier: str | None = None,
    ) -> LLMModel:
        model_row = await self.repo.resolve_model(
            user_id,
            model_id=model_id,
            model_identifier=model_identifier,
        )
        if model_row is None:
            raise ModelNotFoundError("Active LLMModel not found for user")
        return model_row

    def _build_model_config(self, model_row: LLMModel, req: CompletionRequest) -> ModelConfig:
        provider_row = model_row.provider
        provider_type = infer_provider_type(provider_row.name, provider_row.base_url)

        try:
            if isinstance(self.cipher, FernetCipher):
                api_key = self.cipher.decrypt_or_fallback(
                    provider_row.encrypted_api_key,
                    fallback_key_name=provider_type.value,
                    allow_empty=(provider_type == ProviderType.OLLAMA),
                )
            elif provider_row.encrypted_api_key:
                api_key = self.cipher.decrypt(provider_row.encrypted_api_key)
            elif provider_type == ProviderType.OLLAMA:
                api_key = ""
            else:
                raise ProviderConfigError(
                    f"No API key configured for provider {provider_type.value}"
                )
        except SecretDecryptionError as exc:
            raise ProviderConfigError(
                f"Failed to decrypt API key for provider {provider_row.name}"
            ) from exc

        extra_headers: dict[str, str] = {}
        if provider_type == ProviderType.OPENROUTER:
            extra_headers["HTTP-Referer"] = "https://localhost"
            extra_headers["X-Title"] = "NexusAI"

        return ModelConfig(
            provider=provider_type,
            model=model_row.model_identifier,
            api_key=api_key,
            base_url=provider_row.base_url,
            default_max_tokens=req.max_tokens,
            reasoning_effort=req.reasoning_effort,
            extra_headers=extra_headers,
        )

    async def _build_fallback_chain(
        self,
        user_id: uuid.UUID,
        req: CompletionRequest,
    ) -> list[_Candidate]:
        primary = await self._resolve_model(
            user_id,
            model_id=req.model_id,
            model_identifier=req.model_identifier,
        )

        chain: list[_Candidate] = [_Candidate(model_row=primary, used_fallback=False)]
        visited: set[uuid.UUID] = {primary.id}
        current = primary

        for _ in range(self.max_fallback_hops):
            next_id = current.fallback_model_id
            if next_id is None or next_id in visited:
                break
            visited.add(next_id)
            try:
                nxt = await self._resolve_model(user_id, model_id=next_id)
            except ModelNotFoundError:
                break
            chain.append(_Candidate(model_row=nxt, used_fallback=True))
            current = nxt
        return chain

    async def complete(
        self,
        user_id: uuid.UUID,
        req: CompletionRequest,
        *,
        run_id: uuid.UUID | None = None,
        tool_names: list[str] | None = None,
        auto_bind_tools: bool = False,
    ) -> CompletionResult:
        effective_req = self._resolve_request_with_tools(
            req,
            tool_names=tool_names,
            auto_bind_tools=auto_bind_tools,
        )
        chain = await self._build_fallback_chain(user_id, effective_req)
        errors: list[str] = []

        log_event(
            "model.route.planned",
            user_id=str(user_id),
            run_id=str(run_id) if run_id else None,
            candidates=[c.model_row.model_identifier for c in chain],
        )

        for candidate in chain:
            model_row = candidate.model_row
            config = self._build_model_config(model_row, effective_req)
            adapter = self.adapter_factory.build(config, model_id=model_row.id)

            if candidate.used_fallback:
                log_event(
                    "model.fallback.entered",
                    user_id=str(user_id),
                    run_id=str(run_id) if run_id else None,
                    model_identifier=model_row.model_identifier,
                )

            for attempt in range(effective_req.max_retries + 1):
                try:
                    async with self._llm_span(
                        run_id=run_id,
                        model_row=model_row,
                        used_fallback=candidate.used_fallback,
                        attempt=attempt,
                        streaming=False,
                    ) as recorder:
                        result = await asyncio.wait_for(
                            adapter.complete(effective_req, used_fallback=candidate.used_fallback),
                            timeout=effective_req.timeout_seconds,
                        )
                        if not result.content and not result.tool_calls:
                            raise RetryableModelError(
                                f"Empty completion from {model_row.model_identifier}"
                            )

                        cost_usd = compute_cost_usd(
                            model_row,
                            result.usage.prompt_tokens,
                            result.usage.completion_tokens,
                        )
                        result.usage.cost_usd = cost_usd

                        if recorder is not None:
                            recorder.input_tokens = result.usage.prompt_tokens
                            recorder.output_tokens = result.usage.completion_tokens
                            recorder.cost_usd = cost_usd

                    await self.repo.mark_provider_health(
                        model_row.provider_id,
                        is_healthy=True,
                        checked_at=datetime.now(UTC),
                    )
                    total_tokens = result.usage.total_tokens or (
                        result.usage.prompt_tokens + result.usage.completion_tokens
                    )
                    await self.repo.create_usage_log(
                        user_id=user_id,
                        model_id=model_row.id,
                        provider_name=model_row.provider.name,
                        model_identifier=model_row.model_identifier,
                        used_fallback=result.used_fallback,
                        prompt_tokens=result.usage.prompt_tokens,
                        completion_tokens=result.usage.completion_tokens,
                        total_tokens=total_tokens,
                        cost_usd=cost_usd,
                    )
                    log_event(
                        "model.complete.succeeded",
                        user_id=str(user_id),
                        run_id=str(run_id) if run_id else None,
                        model_identifier=model_row.model_identifier,
                        used_fallback=result.used_fallback,
                        total_tokens=total_tokens,
                        cost_usd=str(cost_usd),
                    )
                    return result
                except (ModelAuthError, ProviderConfigError):
                    raise
                except Exception as exc:
                    classified = classify_model_error(exc)
                    if isinstance(classified, ModelAuthError):
                        raise classified
                    errors.append(f"{model_row.model_identifier}#{attempt}: {classified}")
                    log_event(
                        "model.complete.retry",
                        user_id=str(user_id),
                        run_id=str(run_id) if run_id else None,
                        model_identifier=model_row.model_identifier,
                        attempt=attempt,
                        error=str(classified),
                    )
                    if attempt < effective_req.max_retries:
                        await asyncio.sleep(self.base_backoff_seconds * (2**attempt))

            await self.repo.mark_provider_health(
                model_row.provider_id,
                is_healthy=False,
                checked_at=datetime.now(UTC),
            )

        log_event("model.complete.exhausted", user_id=str(user_id), errors=errors)
        raise AllModelsFailedError("All primary and fallback models failed: " + " | ".join(errors))

    async def stream_complete(
        self,
        user_id: uuid.UUID,
        req: CompletionRequest,
        *,
        run_id: uuid.UUID | None = None,
        tool_names: list[str] | None = None,
        auto_bind_tools: bool = False,
    ) -> AsyncIterator[StreamEvent]:
        effective_req = self._resolve_request_with_tools(
            req,
            tool_names=tool_names,
            auto_bind_tools=auto_bind_tools,
        )
        chain = await self._build_fallback_chain(user_id, effective_req)
        errors: list[str] = []

        for candidate in chain:
            model_row = candidate.model_row
            config = self._build_model_config(model_row, effective_req)
            adapter = self.adapter_factory.build(config, model_id=model_row.id)

            content_parts: list[str] = []
            tool_calls_by_id: dict[str, ToolCall] = {}
            usage = UsageSummary()
            emitted_any = False

            try:
                async with self._llm_span(
                    run_id=run_id,
                    model_row=model_row,
                    used_fallback=candidate.used_fallback,
                    attempt=0,
                    streaming=True,
                ) as recorder:
                    async for event in adapter.stream(
                        effective_req,
                        used_fallback=candidate.used_fallback,
                    ):
                        emitted_any = True
                        event.model_id = model_row.id
                        event.model_identifier = model_row.model_identifier
                        event.used_fallback = candidate.used_fallback

                        if event.kind == "delta":
                            content_parts.append(str(event.payload.get("text", "")))
                        elif event.kind == "tool_call":
                            tc_id = str(event.payload.get("id", ""))
                            tool_calls_by_id[tc_id] = ToolCall(
                                id=tc_id,
                                name=str(event.payload.get("name", "")),
                                arguments_json=json.dumps(event.payload.get("args", {})),
                            )
                        elif event.kind == "usage":
                            usage = UsageSummary(
                                prompt_tokens=int(event.payload.get("prompt_tokens", 0)),
                                completion_tokens=int(event.payload.get("completion_tokens", 0)),
                                total_tokens=int(event.payload.get("total_tokens", 0)),
                                cost_usd=Decimal("0"),
                            )
                        yield event

                    if not emitted_any:
                        raise RetryableModelError(f"Empty stream from {model_row.model_identifier}")

                    cost_usd = compute_cost_usd(
                        model_row,
                        usage.prompt_tokens,
                        usage.completion_tokens,
                    )
                    if recorder is not None:
                        recorder.input_tokens = usage.prompt_tokens
                        recorder.output_tokens = usage.completion_tokens
                        recorder.cost_usd = cost_usd

                await self.repo.mark_provider_health(
                    model_row.provider_id,
                    is_healthy=True,
                    checked_at=datetime.now(UTC),
                )
                total_tokens = usage.total_tokens or (
                    usage.prompt_tokens + usage.completion_tokens
                )
                await self.repo.create_usage_log(
                    user_id=user_id,
                    model_id=model_row.id,
                    provider_name=model_row.provider.name,
                    model_identifier=model_row.model_identifier,
                    used_fallback=candidate.used_fallback,
                    prompt_tokens=usage.prompt_tokens,
                    completion_tokens=usage.completion_tokens,
                    total_tokens=total_tokens,
                    cost_usd=cost_usd,
                )
                log_event(
                    "model.stream.succeeded",
                    user_id=str(user_id),
                    run_id=str(run_id) if run_id else None,
                    model_identifier=model_row.model_identifier,
                    used_fallback=candidate.used_fallback,
                    total_tokens=total_tokens,
                    cost_usd=str(cost_usd),
                )
                return
            except (ModelAuthError, ProviderConfigError):
                raise
            except Exception as exc:
                classified = classify_model_error(exc)
                if isinstance(classified, ModelAuthError):
                    raise classified
                errors.append(f"{model_row.model_identifier}: {classified}")
                log_event(
                    "model.stream.failed",
                    user_id=str(user_id),
                    run_id=str(run_id) if run_id else None,
                    model_identifier=model_row.model_identifier,
                    emitted_any=emitted_any,
                    error=str(classified),
                )
                await self.repo.mark_provider_health(
                    model_row.provider_id,
                    is_healthy=False,
                    checked_at=datetime.now(UTC),
                )
                if emitted_any:
                    raise AllModelsFailedError(
                        f"Stream interrupted after partial output: {classified}"
                    ) from classified

        raise AllModelsFailedError("All stream routes failed: " + " | ".join(errors))