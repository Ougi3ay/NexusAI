import pytest
from httpx import AsyncClient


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


@pytest.mark.asyncio
async def test_request_id_security_headers_ready_and_metrics(api_client: AsyncClient) -> None:
    custom_req_id = "req-nexus-phase8-001"
    ready_res = await api_client.get(
        "/api/v1/ready",
        headers={"X-Request-ID": custom_req_id},
    )
    assert ready_res.status_code == 200
    assert ready_res.json()["status"] == "ready"
    assert ready_res.headers.get("X-Request-ID") == custom_req_id
    assert ready_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert ready_res.headers.get("X-Frame-Options") == "DENY"

    metrics_res = await api_client.get("/api/v1/metrics")
    assert metrics_res.status_code == 200
    assert "nexus_http_requests_total" in metrics_res.text


@pytest.mark.asyncio
async def test_evals_run_endpoint(api_client: AsyncClient) -> None:
    headers = await _auth_headers(api_client, "eval-runner@nexus.ai")

    res = await api_client.post(
        "/api/v1/evals/run",
        json={
            "suite_name": "smoke-evals",
            "cases": [
                {
                    "case_id": "c1",
                    "prompt": "What is Nexus AI?",
                    "answer": "Nexus AI is a modular FastAPI and LangGraph platform [1].",
                    "expected_keywords": ["FastAPI", "LangGraph"],
                    "require_citations": True,
                    "max_tokens_allowed": 1000,
                    "tokens_used": 150,
                }
            ],
        },
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["suite_name"] == "smoke-evals"
    assert body["passed_cases"] == 1
    assert body["pass_rate"] == 1.0
