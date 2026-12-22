import json
from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from langchain_core.messages import AIMessage, AIMessageChunk


async def _auth_headers(api_client: AsyncClient, email: str) -> dict[str, str]:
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
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def _setup_model(api_client: AsyncClient, headers: dict[str, str]) -> str:
    provider_res = await api_client.post(
        "/api/v1/models/providers",
        json={"name": "openai", "api_key": "sk-test-conv-key"},
        headers=headers,
    )
    assert provider_res.status_code == 201
    provider_id = provider_res.json()["id"]

    model_res = await api_client.post(
        "/api/v1/models",
        json={
            "provider_id": provider_id,
            "model_identifier": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "input_cost_per_1k": "0.000150",
            "output_cost_per_1k": "0.000600",
        },
        headers=headers,
    )
    assert model_res.status_code == 201
    return str(model_res.json()["id"])


@pytest.mark.asyncio
async def test_conversation_crud_and_multi_turn_message(api_client: AsyncClient) -> None:
    headers = await _auth_headers(api_client, "chat-user@nexus.ai")
    model_id = await _setup_model(api_client, headers)

    create_res = await api_client.post(
        "/api/v1/chat/conversations",
        json={
            "title": "Design Session",
            "default_model_id": model_id,
            "system_prompt": "Be concise and technical.",
        },
        headers=headers,
    )
    assert create_res.status_code == 201
    conv_id = create_res.json()["id"]

    fake_chat = MagicMock()
    fake_chat.ainvoke = AsyncMock(
        return_value=AIMessage(
            content="Use asyncpg with SQLAlchemy 2.0.",
            usage_metadata={"input_tokens": 200, "output_tokens": 50, "total_tokens": 250},
        )
    )

    with patch("nexus.modules.models.service.build_chat_model", return_value=fake_chat):
        msg_res = await api_client.post(
            f"/api/v1/chat/conversations/{conv_id}/messages",
            json={"content": "How should I access PostgreSQL?"},
            headers=headers,
        )

    assert msg_res.status_code == 200
    msg_body = msg_res.json()
    assert msg_body["user_message"]["role"] == "user"
    assert msg_body["assistant_message"]["role"] == "assistant"
    assert msg_body["assistant_message"]["content"] == "Use asyncpg with SQLAlchemy 2.0."

    detail_res = await api_client.get(f"/api/v1/chat/conversations/{conv_id}", headers=headers)
    assert detail_res.status_code == 200
    assert len(detail_res.json()["messages"]) == 2

    del_res = await api_client.delete(f"/api/v1/chat/conversations/{conv_id}", headers=headers)
    assert del_res.status_code == 204


@pytest.mark.asyncio
async def test_conversation_user_isolation(api_client: AsyncClient) -> None:
    owner_headers = await _auth_headers(api_client, "owner@nexus.ai")
    other_headers = await _auth_headers(api_client, "other@nexus.ai")

    create_res = await api_client.post(
        "/api/v1/chat/conversations",
        json={"title": "Private Thread"},
        headers=owner_headers,
    )
    assert create_res.status_code == 201
    conv_id = create_res.json()["id"]

    forbidden_get = await api_client.get(
        f"/api/v1/chat/conversations/{conv_id}", headers=other_headers
    )
    assert forbidden_get.status_code == 404


@pytest.mark.asyncio
async def test_conversation_stream_messages(api_client: AsyncClient) -> None:
    headers = await _auth_headers(api_client, "stream-chat@nexus.ai")
    model_id = await _setup_model(api_client, headers)

    create_res = await api_client.post(
        "/api/v1/chat/conversations",
        json={"default_model_id": model_id},
        headers=headers,
    )
    conv_id = create_res.json()["id"]

    async def _fake_astream(_messages: list[object]) -> AsyncIterator[AIMessageChunk]:
        for chunk in ["Streamed ", "response"]:
            yield AIMessageChunk(content=chunk)

    fake_chat = MagicMock()
    fake_chat.astream = _fake_astream

    with patch("nexus.modules.models.service.build_chat_model", return_value=fake_chat):
        async with api_client.stream(
            "POST",
            f"/api/v1/chat/conversations/{conv_id}/messages/stream",
            json={"content": "Stream a reply"},
            headers=headers,
        ) as response:
            assert response.status_code == 200
            events = [
                json.loads(line.removeprefix("data: "))
                async for line in response.aiter_lines()
                if line.startswith("data: ")
            ]

    deltas = [e["content"] for e in events if e.get("type") == "delta"]
    done_events = [e for e in events if e.get("type") == "done"]
    assert "".join(deltas) == "Streamed response"
    assert len(done_events) == 1

    detail_res = await api_client.get(f"/api/v1/chat/conversations/{conv_id}", headers=headers)
    assert len(detail_res.json()["messages"]) == 2
