from collections.abc import AsyncIterator
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk

from nexus.modules.models.models import LLMModel, LLMProvider, LLMUsageLog
from nexus.modules.models.schemas import ChatTurn, CompletionRequest, ProviderType
from nexus.modules.models.service import (
    ModelRouter,
    ProviderExecutionError,
    _calculate_cost_usd,
    _extract_usage,
)
from nexus.shared.security.crypto import encrypt_secret


def _make_fake_session_with_models(
    primary: tuple[LLMModel, LLMProvider],
    fallback: tuple[LLMModel, LLMProvider] | None = None,
) -> MagicMock:
    """Build a lightweight mock AsyncSession for unit testing ModelRouter."""
    session = MagicMock()
    session.added: list[object] = []  # type: ignore

    def _add(obj: object) -> None:
        session.added.append(obj)

    session.add.side_effect = _add
    session.flush = AsyncMock()

    primary_result = MagicMock()
    primary_result.first.return_value = primary

    fallback_result = MagicMock()
    fallback_result.first.return_value = fallback

    session.execute = AsyncMock(side_effect=[primary_result, fallback_result])
    return session


def _build_provider_and_model(
    *,
    name: ProviderType,
    model_identifier: str,
    input_cost_per_1k: Decimal,
    output_cost_per_1k: Decimal,
    fallback_model: LLMModel | None = None,
    api_key: str | None = "sk-test-key",
) -> tuple[LLMProvider, LLMModel]:
    provider = LLMProvider(
        id=uuid4(),
        user_id=None,
        name=name.value,
        base_url=None,
        encrypted_api_key=encrypt_secret(api_key) if api_key else None,
        is_active=True,
        is_healthy=True,
    )
    model = LLMModel(
        id=uuid4(),
        provider_id=provider.id,
        model_identifier=model_identifier,
        display_name=model_identifier,
        capabilities={"streaming": True, "tool_calling": True},
        input_cost_per_1k=input_cost_per_1k,
        output_cost_per_1k=output_cost_per_1k,
        fallback_model_id=fallback_model.id if fallback_model else None,
        is_active=True,
    )
    model.provider = provider
    model.fallback_model = fallback_model
    provider.models = [model]
    return provider, model


def test_calculate_cost_precision() -> None:
    _, model = _build_provider_and_model(
        name=ProviderType.OPENAI,
        model_identifier="gpt-4o",
        input_cost_per_1k=Decimal("0.002500"),
        output_cost_per_1k=Decimal("0.010000"),
    )
    cost = _calculate_cost_usd(
        model=model,
        prompt_tokens=1500,
        completion_tokens=500,
    )
    assert cost == Decimal("0.008750")


def test_extract_usage_prefers_usage_metadata_then_response_metadata() -> None:
    turns = [ChatTurn(role="user", content="hi")]

    msg_with_meta = AIMessage(
        content="hi",
        usage_metadata={"input_tokens": 120, "output_tokens": 45, "total_tokens": 165},
    )
    assert _extract_usage(msg_with_meta, turns, "hi") == (120, 45)

    msg_with_resp_meta = AIMessage(
        content="hi",
        response_metadata={"token_usage": {"prompt_tokens": 80, "completion_tokens": 20}},
    )
    assert _extract_usage(msg_with_resp_meta, turns, "hi") == (80, 20)


@pytest.mark.asyncio
async def test_complete_calculates_cost_and_logs_usage() -> None:
    primary_provider, primary_model = _build_provider_and_model(
        name=ProviderType.OPENAI,
        model_identifier="gpt-4o",
        input_cost_per_1k=Decimal("0.005000"),
        output_cost_per_1k=Decimal("0.015000"),
    )
    session = _make_fake_session_with_models(primary=(primary_model, primary_provider))
    router = ModelRouter(session)

    fake_chat = MagicMock()
    fake_chat.ainvoke = AsyncMock(
        return_value=AIMessage(
            content="Hello from primary",
            usage_metadata={"input_tokens": 1000, "output_tokens": 200, "total_tokens": 1200},
        )
    )

    request = CompletionRequest(
        model_id=primary_model.id,
        messages=[ChatTurn(role="user", content="Say hello")],
        max_retries=0,
    )

    with patch("nexus.modules.models.service.build_chat_model", return_value=fake_chat):
        result = await router.complete(user_id=uuid4(), request=request)

    assert result.content == "Hello from primary"
    assert result.used_fallback is False
    assert result.model_identifier == "gpt-4o"
    assert result.usage.prompt_tokens == 1000
    assert result.usage.completion_tokens == 200
    assert result.usage.total_tokens == 1200
    assert result.usage.cost_usd == Decimal("0.008000")

    usage_logs = [item for item in session.added if isinstance(item, LLMUsageLog)]
    assert len(usage_logs) == 1
    assert usage_logs[0].cost_usd == Decimal("0.008000")
    assert usage_logs[0].used_fallback is False


@pytest.mark.asyncio
async def test_complete_falls_back_when_primary_fails() -> None:
    fallback_provider, fallback_model = _build_provider_and_model(
        name=ProviderType.ANTHROPIC,
        model_identifier="claude-sonnet-4-6",
        input_cost_per_1k=Decimal("0.003000"),
        output_cost_per_1k=Decimal("0.015000"),
    )
    primary_provider, primary_model = _build_provider_and_model(
        name=ProviderType.OPENAI,
        model_identifier="gpt-4o",
        input_cost_per_1k=Decimal("0.005000"),
        output_cost_per_1k=Decimal("0.015000"),
        fallback_model=fallback_model,
    )
    session = _make_fake_session_with_models(
        primary=(primary_model, primary_provider),
        fallback=(fallback_model, fallback_provider),
    )
    router = ModelRouter(session)

    failing_chat = MagicMock()
    failing_chat.ainvoke = AsyncMock(side_effect=RuntimeError("Upstream 503"))

    healthy_fallback_chat = MagicMock()
    healthy_fallback_chat.ainvoke = AsyncMock(
        return_value=AIMessage(
            content="Fallback response",
            usage_metadata={"input_tokens": 500, "output_tokens": 100, "total_tokens": 600},
        )
    )

    request = CompletionRequest(
        model_id=primary_model.id,
        messages=[ChatTurn(role="user", content="Need resilient answer")],
        max_retries=0,
    )

    with patch(
        "nexus.modules.models.service.build_chat_model",
        side_effect=[failing_chat, healthy_fallback_chat],
    ):
        result = await router.complete(user_id=uuid4(), request=request)

    assert result.content == "Fallback response"
    assert result.used_fallback is True
    assert result.provider == ProviderType.ANTHROPIC
    assert result.model_identifier == "claude-sonnet-4-6"
    assert result.usage.cost_usd == Decimal("0.003000")


@pytest.mark.asyncio
async def test_complete_raises_when_primary_and_fallback_fail() -> None:
    fallback_provider, fallback_model = _build_provider_and_model(
        name=ProviderType.GEMINI,
        model_identifier="gemini-2.5-pro",
        input_cost_per_1k=Decimal("0.001250"),
        output_cost_per_1k=Decimal("0.005000"),
    )
    primary_provider, primary_model = _build_provider_and_model(
        name=ProviderType.OPENAI,
        model_identifier="gpt-4o",
        input_cost_per_1k=Decimal("0.005000"),
        output_cost_per_1k=Decimal("0.015000"),
        fallback_model=fallback_model,
    )
    session = _make_fake_session_with_models(
        primary=(primary_model, primary_provider),
        fallback=(fallback_model, fallback_provider),
    )
    router = ModelRouter(session)

    bad_chat = MagicMock()
    bad_chat.ainvoke = AsyncMock(side_effect=TimeoutError("Timed out"))

    request = CompletionRequest(
        model_id=primary_model.id,
        messages=[ChatTurn(role="user", content="Hello")],
        max_retries=0,
    )

    with (
        patch("nexus.modules.models.service.build_chat_model", return_value=bad_chat),
        pytest.raises(ProviderExecutionError),
    ):
        await router.complete(user_id=uuid4(), request=request)


@pytest.mark.asyncio
async def test_stream_complete_yields_chunks() -> None:
    primary_provider, primary_model = _build_provider_and_model(
        name=ProviderType.OLLAMA,
        model_identifier="llama3.2",
        input_cost_per_1k=Decimal("0"),
        output_cost_per_1k=Decimal("0"),
        api_key=None,
    )
    session = _make_fake_session_with_models(primary=(primary_model, primary_provider))
    router = ModelRouter(session)

    async def _fake_astream(_messages: list[object]) -> AsyncIterator[AIMessageChunk]:
        for token in ["Nexus ", "streaming ", "works"]:
            yield AIMessageChunk(content=token)

    fake_chat = MagicMock()
    fake_chat.astream = _fake_astream

    request = CompletionRequest(
        model_id=primary_model.id,
        messages=[ChatTurn(role="user", content="Stream a greeting")],
    )

    with patch("nexus.modules.models.service.build_chat_model", return_value=fake_chat):
        chunks = [chunk async for chunk in router.stream_complete(user_id=uuid4(), request=request)]

    assert "".join(chunks) == "Nexus streaming works"
