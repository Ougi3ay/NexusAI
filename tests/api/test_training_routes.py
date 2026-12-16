from collections import deque
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.v1.training import get_job_queue
from nexus.infrastructure.workers.queue import JobQueue
from nexus.infrastructure.workers.trainer_worker import process_single_training_job
from nexus.main import app


class _InMemoryQueue(JobQueue):
    def __init__(self) -> None:
        self.items: deque[UUID] = deque()
        self.cancelled: set[UUID] = set()

    async def enqueue_job(self, job_id: UUID) -> None:
        self.items.append(job_id)

    async def dequeue_job(self, timeout_seconds: int = 2) -> UUID | None:
        return self.items.popleft() if self.items else None

    async def request_cancel(self, job_id: UUID) -> None:
        self.cancelled.add(job_id)

    async def is_cancel_requested(self, job_id: UUID) -> bool:
        return job_id in self.cancelled


def _target_apps(api_client: AsyncClient) -> list[Any]:
    apps: list[Any] = [app]
    transport_app = getattr(getattr(api_client, "_transport", None), "app", None)
    if transport_app is not None and transport_app not in apps:
        apps.append(transport_app)
    return apps


def _clear_queue_overrides(target_apps: list[Any]) -> None:
    for target in target_apps:
        overrides = getattr(target, "dependency_overrides", {})
        keys_to_remove = [
            k
            for k in overrides
            if k is get_job_queue or getattr(k, "__name__", "") == "get_job_queue"
        ]
        for k in keys_to_remove:
            overrides.pop(k, None)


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
async def test_training_dataset_job_worker_and_cancel_endpoints(
    api_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    test_queue = _InMemoryQueue()
    apps = _target_apps(api_client)

    async def _override_queue() -> AsyncIterator[JobQueue]:
        yield test_queue

    _clear_queue_overrides(apps)
    for target in apps:
        target.dependency_overrides[get_job_queue] = _override_queue

    try:
        headers = await _auth_headers(api_client, "trainer@nexus.ai")

        ds_res = await api_client.post(
            "/api/v1/training/datasets",
            json={
                "name": "Domain QA v1",
                "storage_uri": "s3://nexus-artifacts/domain_qa.jsonl",
                "samples": [
                    {"instruction": "What is RAG?", "output": "Retrieval-Augmented Generation."},
                ],
            },
            headers=headers,
        )
        assert ds_res.status_code == 201
        dataset_id = ds_res.json()["id"]

        job_res = await api_client.post(
            "/api/v1/training/jobs",
            json={
                "dataset_id": dataset_id,
                "base_model": "meta-llama/Llama-3.1-8B",
                "method": "qlora",
                "hyperparameters": {"epochs": 2, "batch_size": 4, "learning_rate": 0.0002},
            },
            headers=headers,
        )
        assert job_res.status_code == 201
        job_id_str = job_res.json()["id"]
        assert job_res.json()["status"] == "queued"

        assert len(test_queue.items) == 1
        queued_job_id = await test_queue.dequeue_job()
        assert queued_job_id is not None
        await process_single_training_job(
            session=db_session,
            queue=test_queue,
            job_id=queued_job_id,
        )

        status_res = await api_client.get(f"/api/v1/training/jobs/{job_id_str}", headers=headers)
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "completed"
        assert status_res.json()["artifact_uri"] is not None

        job2_res = await api_client.post(
            "/api/v1/training/jobs",
            json={
                "dataset_id": dataset_id,
                "base_model": "meta-llama/Llama-3.1-8B",
                "method": "lora",
            },
            headers=headers,
        )
        assert job2_res.status_code == 201
        job2_id = job2_res.json()["id"]

        cancel_res = await api_client.post(
            f"/api/v1/training/jobs/{job2_id}/cancel",
            headers=headers,
        )
        assert cancel_res.status_code == 200
        assert cancel_res.json()["status"] == "cancelled"
    finally:
        _clear_queue_overrides(apps)
