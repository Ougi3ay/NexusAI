from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from langchain_core.messages import AIMessage, AIMessageChunk


async def _register_and_login(api_client: AsyncClient, email: str) -> dict[str, str]:
    password = "StrongPassword123!"
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password},
    )
    assert reg.status_code == 201

    login = await api_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_api_complete_with_fallback_and_cost(api_client: AsyncClient) -> None:
    headers = await _register_and_login(api_client, "router-api@nexus.ai")

    primary_provider = await api_client.post(
        "/api/v1/models/providers",
        json={"name": "openai", "api_key": "sk-primary-test"},
        headers=headers,
    )
    assert primary_provider.status_code == 201
    primary_provider_id = primary_provider.json()["id"]

    fallback_provider = await api_client.post(
        "/api/v1/models/providers",
        json={"name": "anthropic", "api_key": "sk-ant-test"},
        headers=headers,
    )
    assert fallback_provider.status_code == 201
    fallback_provider_id = fallback_provider.json()["id"]

    fallback_model = await api_client.post(
        "/api/v1/models",
        json={
            "provider_id": fallback_provider_id,
            "model_identifier": "claude-sonnet-4-6",
            "display_name": "Claude Sonnet",
            "input_cost_per_1k": "0.003000",
            "output_cost_per_1k": "0.015000",
        },
        headers=headers,
    )
    assert fallback_model.status_code == 201
    fallback_model_id = fallback_model.json()["id"]

    primary_model = await api_client.post(
        "/api/v1/models",
        json={
            "provider_id": primary_provider_id,
            "model_identifier": "gpt-4o",
            "display_name": "GPT-4o",
            "input_cost_per_1k": "0.005000",
            "output_cost_per_1k": "0.015000",
            "fallback_model_id": fallback_model_id,
        },
        headers=headers,
    )
    assert primary_model.status_code == 201
    primary_model_id = primary_model.json()["id"]

    failing_chat = MagicMock()
    failing_chat.ainvoke = AsyncMock(side_effect=RuntimeError("Primary unavailable"))

    fallback_chat = MagicMock()
    fallback_chat.ainvoke = AsyncMock(
        return_value=AIMessage(
            content="Recovered via fallback",
            usage_metadata={"input_tokens": 2000, "output_tokens": 500, "total_tokens": 2500},
        )
    )

    with patch(
        "nexus.modules.models.service.build_chat_model",
        side_effect=[failing_chat, fallback_chat],
    ):
        res = await api_client.post(
            "/api/v1/models/complete",
            json={
                "model_id": primary_model_id,
                "messages": [{"role": "user", "content": "Test fallback route"}],
                "max_retries": 0,
            },
            headers=headers,
        )

    assert res.status_code == 200
    body = res.json()
    assert body["content"] == "Recovered via fallback"
    assert body["used_fallback"] is True
    assert body["model_identifier"] == "claude-sonnet-4-6"
    assert body["usage"]["prompt_tokens"] == 2000
    assert body["usage"]["completion_tokens"] == 500
    # (2 * 0.003) + (0.5 * 0.015) = 0.006 + 0.0075 = 0.0135
    assert body["usage"]["cost_usd"] == "0.013500"


@pytest.mark.asyncio
async def test_api_stream_sse_endpoint(api_client: AsyncClient) -> None:
    headers = await _register_and_login(api_client, "stream-api@nexus.ai")

    provider_res = await api_client.post(
        "/api/v1/models/providers",
        json={"name": "ollama", "base_url": "http://localhost:11434"},
        headers=headers,
    )
    assert provider_res.status_code == 201
    provider_id = provider_res.json()["id"]

    model_res = await api_client.post(
        "/api/v1/models",
        json={
            "provider_id": provider_id,
            "model_identifier": "llama3.2",
            "display_name": "Llama 3.2",
        },
        headers=headers,
    )
    assert model_res.status_code == 201
    model_id = model_res.json()["id"]

    async def _fake_astream(_messages: list[object]) -> AsyncIterator[AIMessageChunk]:
        for part in ["Hello ", "World"]:
            yield AIMessageChunk(content=part)

    fake_chat = MagicMock()
    fake_chat.astream = _fake_astream

    with patch("nexus.modules.models.service.build_chat_model", return_value=fake_chat):
        async with api_client.stream(
            "POST",
            "/api/v1/models/stream",
            json={
                "model_id": model_id,
                "messages": [{"role": "user", "content": "Stream hello world"}],
            },
            headers=headers,
        ) as stream_res:
            assert stream_res.status_code == 200
            assert "text/event-stream" in stream_res.headers["content-type"]
            lines = [line async for line in stream_res.aiter_lines() if line]

    assert "data: Hello " in lines
    assert "data: World" in lines
    assert "data: [DONE]" in lines
