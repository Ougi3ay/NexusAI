import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.observability.models import AuditLog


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
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


@pytest.mark.asyncio
async def test_list_tools_and_execute_sandbox_with_audit_log(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    headers = await _register_and_login(api_client, "tool-runner@nexus.ai")

    list_res = await api_client.get("/api/v1/tools", headers=headers)
    assert list_res.status_code == 200
    tool_names = {item["name"] for item in list_res.json()}
    assert {"python_sandbox", "http_request"}.issubset(tool_names)

    exec_res = await api_client.post(
        "/api/v1/tools/execute",
        json={
            "tool_name": "python_sandbox",
            "arguments": {"code": "nums = [2, 4, 6, 8]\nresult = sum(nums)"},
        },
        headers=headers,
    )
    assert exec_res.status_code == 200
    body = exec_res.json()
    assert body["status"] == "success"
    assert body["output"]["result"] == 20
    assert body["audit_log_id"] is not None

    logs = (
        (await db_session.execute(select(AuditLog).where(AuditLog.resource_id == "python_sandbox")))
        .scalars()
        .all()
    )
    assert any(log.status == "success" for log in logs)


@pytest.mark.asyncio
async def test_execute_unknown_tool_returns_404(api_client: AsyncClient) -> None:
    headers = await _register_and_login(api_client, "missing-tool@nexus.ai")

    res = await api_client.post(
        "/api/v1/tools/execute",
        json={"tool_name": "nonexistent_tool", "arguments": {}},
        headers=headers,
    )
    assert res.status_code == 404
