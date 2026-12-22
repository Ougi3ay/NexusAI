from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver

from nexus.modules.agent.orchestrator import AgentOrchestrator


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


async def _register_test_model(api_client: AsyncClient, headers: dict[str, str]) -> str:
    prov = await api_client.post(
        "/api/v1/models/providers",
        json={"name": "openai", "api_key": "sk-agent-test-key"},
        headers=headers,
    )
    assert prov.status_code == 201
    model = await api_client.post(
        "/api/v1/models",
        json={
            "provider_id": prov.json()["id"],
            "model_identifier": "gpt-4o-mini",
            "display_name": "GPT-4o Mini",
            "input_cost_per_1k": "0.000150",
            "output_cost_per_1k": "0.000600",
        },
        headers=headers,
    )
    assert model.status_code == 201
    return str(model.json()["id"])


@pytest.mark.asyncio
async def test_agent_run_and_hitl_resume_via_api(api_client: AsyncClient) -> None:
    headers = await _auth_headers(api_client, "agent-runtime@nexus.ai")
    model_id = await _register_test_model(api_client, headers)

    shared_saver = MemorySaver()
    orig_init = AgentOrchestrator.__init__

    def _patched_init(
        self: AgentOrchestrator, session: object, checkpointer: object = None
    ) -> None:
        orig_init(self, session, checkpointer=shared_saver)  # type: ignore[arg-type]

    fake_chat = MagicMock()
    fake_chat.ainvoke = AsyncMock(
        return_value=AIMessage(
            content="Approval granted; maintenance completed.",
            usage_metadata={"input_tokens": 100, "output_tokens": 40, "total_tokens": 140},
        )
    )

    with (
        patch.object(AgentOrchestrator, "__init__", _patched_init),
        patch("nexus.modules.models.service.build_chat_model", return_value=fake_chat),
    ):
        run_res = await api_client.post(
            "/api/v1/agent/run",
            json={
                "thread_id": "task-101",
                "prompt": "Please delete all stale cache entries",
                "model_id": model_id,
                "require_approval_for_keywords": ["delete all"],
            },
            headers=headers,
        )
        assert run_res.status_code == 200
        paused_body = run_res.json()
        assert paused_body["status"] == "interrupted"
        assert paused_body["interrupt_payload"] is not None

        resume_res = await api_client.post(
            "/api/v1/agent/resume",
            json={"thread_id": "task-101", "decision": {"approved": True}},
            headers=headers,
        )
        assert resume_res.status_code == 200
        resumed_body = resume_res.json()
        assert resumed_body["status"] == "completed"
        assert resumed_body["response"] == "Approval granted; maintenance completed."
        assert resumed_body["tokens_used"] == 140
