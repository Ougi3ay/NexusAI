from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from nexus.modules.models.exceptions import ModelNotFoundError, ProviderConfigError
from nexus.modules.models.models import LLMModel
from nexus.modules.models.schemas import (
    ChatTurn,
    CompletionRequest,
    CompletionResult,
    ModelConfig,
    ProviderType,
    ToolCall,
    UsageSummary,
)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
_THOUSAND = Decimal("1000")
_USD_QUANT = Decimal("0.000001")


class ModelExecutionError(RuntimeError):
    """Base error raised when model execution fails across all candidates."""


class ModelAuthError(ModelExecutionError):
    """Invalid credentials or forbidden access; do not retry or fall back."""


class RetryableModelError(ModelExecutionError):
    """Transient provider failure, rate limit, timeout, or empty reasoning output."""


class AllModelsFailedError(ModelExecutionError):
    """Raised when primary and fallback models all fail."""


@dataclass(slots=True)
class StreamEvent:
    kind: str  # "reasoning" | "delta" | "tool_call" | "usage" | "done"
    payload: dict[str, Any]
    model_id: uuid.UUID | None = None
    model_identifier: str | None = None
    used_fallback: bool = False


class ChatAdapter(Protocol):
    async def complete(
        self,
        req: CompletionRequest,
        *,
        used_fallback: bool = False,
    ) -> CompletionResult: ...

    async def stream(
        self,
        req: CompletionRequest,
        *,
        used_fallback: bool = False,
    ) -> AsyncIterator[StreamEvent]: ...


class AdapterFactory(Protocol):
    def build(
        self,
        config: ModelConfig,
        *,
        model_id: uuid.UUID | None = None,
    ) -> ChatAdapter: ...


def classify_model_error(exc: Exception) -> Exception:
    """Map SDK/HTTP exceptions into auth vs. retryable execution errors."""
    if isinstance(
        exc,
        (
            ModelAuthError,
            RetryableModelError,
            ModelNotFoundError,
            ProviderConfigError,
        ),
    ):
        return exc

    status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status_code in (401, 403):
        return ModelAuthError(str(exc))
    if status_code in (408, 409, 429, 500, 502, 503, 504):
        return RetryableModelError(str(exc))

    msg = str(exc).lower()
    if any(
        token in msg
        for token in ("401", "403", "unauthorized", "invalid api key", "forbidden")
    ):
        return ModelAuthError(str(exc))
    if any(
        token in msg
        for token in (
            "429",
            "rate limit",
            "timeout",
            "timed out",
            "502",
            "503",
            "504",
            "connection",
        )
    ):
        return RetryableModelError(str(exc))

    return RetryableModelError(str(exc))


def infer_provider_type(provider_name: str, base_url: str | None) -> ProviderType:
    normalized = provider_name.strip().lower()
    if base_url and "openrouter.ai" in base_url.lower():
        return ProviderType.OPENROUTER
    for member in ProviderType:
        if member.value in normalized:
            return member
    return ProviderType.OPENAI


def compute_cost_usd(
    model_row: LLMModel,
    prompt_tokens: int,
    completion_tokens: int,
) -> Decimal:
    input_cost = (Decimal(prompt_tokens) / _THOUSAND) * model_row.input_cost_per_1k
    output_cost = (Decimal(completion_tokens) / _THOUSAND) * model_row.output_cost_per_1k
    return (input_cost + output_cost).quantize(_USD_QUANT)


def build_langchain_chat_model(config: ModelConfig) -> BaseChatModel:
    headers = dict(config.extra_headers)

    match config.provider:
        case ProviderType.OPENROUTER:
            headers.setdefault("HTTP-Referer", "https://localhost")
            headers.setdefault("X-Title", "NexusAI")
            kwargs: dict[str, Any] = {
                "model": config.model,
                "api_key": config.api_key,
                "base_url": config.base_url or OPENROUTER_BASE_URL,
                "max_tokens": config.default_max_tokens,
                "default_headers": headers,
            }
            if config.reasoning_effort:
                kwargs["model_kwargs"] = {"reasoning": {"effort": config.reasoning_effort}}
            return ChatOpenAI(**kwargs)
        case ProviderType.OPENAI:
            return ChatOpenAI(
                model=config.model,
                api_key=config.api_key,
                base_url=config.base_url,
                max_tokens=config.default_max_tokens,
                default_headers=headers or None,
            )
        case ProviderType.ANTHROPIC:
            return ChatAnthropic(
                model=config.model,
                api_key=config.api_key,
                max_tokens=config.default_max_tokens,
                default_headers=headers or None,
            )
        case ProviderType.GEMINI:
            return ChatGoogleGenerativeAI(
                model=config.model,
                google_api_key=config.api_key,
                max_output_tokens=config.default_max_tokens,
            )
        case ProviderType.OLLAMA:
            return ChatOllama(
                model=config.model,
                base_url=config.base_url or "http://localhost:11434",
                num_predict=config.default_max_tokens,
            )
        case ProviderType.HUGGINGFACE:
            endpoint = HuggingFaceEndpoint(
                repo_id=config.model,
                huggingfacehub_api_token=config.api_key,
                max_new_tokens=config.default_max_tokens,
            )
            return ChatHuggingFace(llm=endpoint)


def _safe_parse_args(raw_args: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_args or "{}")
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        return {"_raw": raw_args}


def to_lc_messages(turns: list[ChatTurn]) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for turn in turns:
        if turn.role == "system":
            messages.append(SystemMessage(content=turn.content))
        elif turn.role == "user":
            messages.append(HumanMessage(content=turn.content))
        elif turn.role == "tool":
            messages.append(ToolMessage(content=turn.content, tool_call_id=turn.tool_call_id or ""))
        elif turn.role == "assistant":
            lc_tool_calls = [
                {
                    "id": tc.id,
                    "name": tc.name,
                    "args": _safe_parse_args(tc.arguments_json),
                    "type": "tool_call",
                }
                for tc in turn.tool_calls
            ]
            messages.append(AIMessage(content=turn.content, tool_calls=lc_tool_calls))
    return messages


def _extract_usage(msg: AIMessage | AIMessageChunk) -> UsageSummary:
    meta = getattr(msg, "usage_metadata", None) or {}
    details = meta.get("output_token_details") or {}
    reasoning_tokens = int(details.get("reasoning", 0) or 0)
    prompt_tokens = int(meta.get("input_tokens", 0) or 0)
    completion_tokens = int(meta.get("output_tokens", 0) or 0)
    total_tokens = int(meta.get("total_tokens", 0) or (prompt_tokens + completion_tokens))
    return UsageSummary(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        reasoning_tokens=reasoning_tokens,
        total_tokens=total_tokens,
        cost_usd=Decimal("0"),
    )


def coerce_lc_chunk_to_events(chunk: AIMessage | AIMessageChunk) -> list[StreamEvent]:
    events: list[StreamEvent] = []
    reasoning = chunk.additional_kwargs.get("reasoning_content") or chunk.additional_kwargs.get(
        "reasoning"
    )
    if isinstance(reasoning, str) and reasoning:
        events.append(StreamEvent(kind="reasoning", payload={"text": reasoning}))

    if isinstance(chunk.content, str) and chunk.content:
        events.append(StreamEvent(kind="delta", payload={"text": chunk.content}))

    for tc in getattr(chunk, "tool_calls", None) or []:
        events.append(
            StreamEvent(
                kind="tool_call",
                payload={
                    "id": tc.get("id") or "",
                    "name": tc.get("name") or "",
                    "args": tc.get("args") or {},
                },
            )
        )

    meta = getattr(chunk, "usage_metadata", None) or {}
    if meta:
        events.append(
            StreamEvent(
                kind="usage",
                payload={
                    "prompt_tokens": meta.get("input_tokens", 0),
                    "completion_tokens": meta.get("output_tokens", 0),
                    "total_tokens": meta.get("total_tokens", 0),
                },
            )
        )
    return events


class LangChainModelAdapter:
    def __init__(
        self,
        config: ModelConfig,
        *,
        model_id: uuid.UUID | None = None,
        llm: BaseChatModel | None = None,
    ) -> None:
        self.config = config
        self.model_id = model_id
        self._llm = llm or build_langchain_chat_model(config)

    def _bind_request(self, req: CompletionRequest) -> Any:
        bind_kwargs: dict[str, Any] = {
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
        }
        if self.config.provider == ProviderType.GEMINI:
            bind_kwargs.pop("max_tokens", None)
            bind_kwargs["max_output_tokens"] = req.max_tokens
        elif self.config.provider == ProviderType.OLLAMA:
            bind_kwargs.pop("max_tokens", None)
            bind_kwargs["num_predict"] = req.max_tokens

        runnable = self._llm.bind(**bind_kwargs)
        if req.tools:
            runnable = runnable.bind_tools(req.tools)
        return runnable

    async def complete(
        self,
        req: CompletionRequest,
        *,
        used_fallback: bool = False,
    ) -> CompletionResult:
        runnable = self._bind_request(req)
        msg: AIMessage = await runnable.ainvoke(to_lc_messages(req.messages))

        tool_calls = [
            ToolCall(
                id=str(tc.get("id") or ""),
                name=str(tc.get("name") or ""),
                arguments_json=json.dumps(tc.get("args") or {}),
            )
            for tc in (msg.tool_calls or [])
        ]
        content = msg.content if isinstance(msg.content, str) else json.dumps(msg.content)
        finish_reason = (msg.response_metadata or {}).get("finish_reason")

        return CompletionResult(
            content=content,
            tool_calls=tool_calls,
            provider=self.config.provider,
            model_identifier=self.config.model,
            model_id=self.model_id,
            used_fallback=used_fallback,
            finish_reason=str(finish_reason) if finish_reason is not None else None,
            usage=_extract_usage(msg),
        )

    async def stream(
        self,
        req: CompletionRequest,
        *,
        used_fallback: bool = False,
    ) -> AsyncIterator[StreamEvent]:
        runnable = self._bind_request(req)
        accumulated_usage = UsageSummary()
        saw_usage = False

        async for chunk in runnable.astream(to_lc_messages(req.messages)):
            if not isinstance(chunk, (AIMessage, AIMessageChunk)):
                continue

            chunk_usage = _extract_usage(chunk)
            if chunk_usage.total_tokens or chunk_usage.prompt_tokens or chunk_usage.completion_tokens:
                accumulated_usage = chunk_usage
                saw_usage = True

            for event in coerce_lc_chunk_to_events(chunk):
                event.model_id = self.model_id
                event.model_identifier = self.config.model
                event.used_fallback = used_fallback
                yield event

        if saw_usage:
            yield StreamEvent(
                kind="usage",
                payload={
                    "prompt_tokens": accumulated_usage.prompt_tokens,
                    "completion_tokens": accumulated_usage.completion_tokens,
                    "reasoning_tokens": accumulated_usage.reasoning_tokens,
                    "total_tokens": accumulated_usage.total_tokens,
                },
                model_id=self.model_id,
                model_identifier=self.config.model,
                used_fallback=used_fallback,
            )

        yield StreamEvent(
            kind="done",
            payload={"finish_reason": "stop"},
            model_id=self.model_id,
            model_identifier=self.config.model,
            used_fallback=used_fallback,
        )


class LangChainAdapterFactory:
    def build(
        self,
        config: ModelConfig,
        *,
        model_id: uuid.UUID | None = None,
    ) -> ChatAdapter:
        return LangChainModelAdapter(config=config, model_id=model_id)