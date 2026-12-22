from decimal import Decimal
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from httpx import AsyncClient

from nexus.modules.models.schemas import CompletionResult, ProviderType, UsageSummary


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
async def test_rag_ingest_hybrid_search_and_cited_query(api_client: AsyncClient) -> None:
    headers = await _auth_headers(api_client, "rag-user@nexus.ai")

    ingest_res = await api_client.post(
        "/api/v1/rag/ingest",
        json={
            "title": "Nexus Architecture Guide",
            "content": (
                "Nexus AI uses FastAPI, SQLAlchemy async, and PostgreSQL with pgvector. "
                "Hybrid search blends cosine similarity with PostgreSQL full-text ranking."
            ),
            "source_uri": "docs/architecture.md",
            "chunk_size": 120,
            "chunk_overlap": 20,
        },
        headers=headers,
    )
    assert ingest_res.status_code == 200
    ingest_body = ingest_res.json()
    assert ingest_body["chunks_created"] >= 1
    doc_id = ingest_body["document_id"]

    search_res = await api_client.post(
        "/api/v1/rag/search",
        json={
            "query": "pgvector hybrid search",
            "top_k": 3,
            "vector_weight": 0.7,
            "document_ids": [doc_id],
        },
        headers=headers,
    )
    assert search_res.status_code == 200
    hits = search_res.json()
    assert len(hits) >= 1
    assert hits[0]["document_id"] == doc_id

    fake_completion = CompletionResult(
        content="Nexus AI combines pgvector cosine similarity with full-text search [1].",
        provider=ProviderType.OPENAI,
        model_identifier="gpt-4o-mini",
        model_id=uuid4(),
        used_fallback=False,
        usage=UsageSummary(
            prompt_tokens=150,
            completion_tokens=30,
            total_tokens=180,
            cost_usd=Decimal("0.000050"),
        ),
    )

    with patch(
        "nexus.modules.models.router.ModelRouter.complete",
        new=AsyncMock(return_value=fake_completion),
    ):
        query_res = await api_client.post(
            "/api/v1/rag/query",
            json={
                "query": "How does hybrid search work in Nexus AI?",
                "top_k": 3,
                "document_ids": [doc_id],
            },
            headers=headers,
        )

    assert query_res.status_code == 200
    q_body = query_res.json()
    assert "[1]" in q_body["answer"]
    assert len(q_body["citations"]) >= 1
    assert q_body["citations"][0]["document_id"] == doc_id
    assert len(q_body["retrieved_chunks"]) >= 1
