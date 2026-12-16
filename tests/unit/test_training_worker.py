from collections import deque
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from nexus.core.domain.training import (
    DatasetRegisterRequest,
    FineTuneMethod,
    Hyperparameters,
    JobStatus,
    TrainingJobCreate,
)
from nexus.infrastructure.db.models import TrainingDataset, TrainingJob
from nexus.infrastructure.workers.trainer_worker import process_single_training_job
from nexus.services.training_service import DatasetValidationError, TrainingService


class _MemoryJobQueue:
    def __init__(self) -> None:
        self.enqueued: deque[UUID] = deque()
        self.cancelled: set[UUID] = set()

    async def enqueue_job(self, job_id: UUID) -> None:
        self.enqueued.append(job_id)

    async def dequeue_job(self, timeout_seconds: int = 2) -> UUID | None:
        return self.enqueued.popleft() if self.enqueued else None

    async def request_cancel(self, job_id: UUID) -> None:
        self.cancelled.add(job_id)

    async def is_cancel_requested(self, job_id: UUID) -> bool:
        return job_id in self.cancelled


def _make_session(
    datasets: dict[UUID, TrainingDataset],
    jobs: dict[UUID, TrainingJob],
) -> MagicMock:
    session = MagicMock()
    now = datetime(2026, 12, 16, 12, 0, 0, tzinfo=UTC)

    def _add(obj: object) -> None:
        if isinstance(obj, TrainingDataset):
            if obj.id is None:
                obj.id = uuid4()
            if obj.created_at is None:
                obj.created_at = now
            if obj.updated_at is None:
                obj.updated_at = now
            datasets[obj.id] = obj
        elif isinstance(obj, TrainingJob):
            if obj.id is None:
                obj.id = uuid4()
            if obj.created_at is None:
                obj.created_at = now
            if obj.updated_at is None:
                obj.updated_at = now
            jobs[obj.id] = obj

    async def _refresh(obj: object) -> None:
        _add(obj)

    async def _execute(stmt: object) -> MagicMock:
        sql = str(stmt)
        result = MagicMock()
        if "training_datasets" in sql:
            validated = [ds for ds in datasets.values() if ds.is_validated]
            result.scalar_one_or_none.return_value = validated[0] if validated else None
        elif "training_jobs" in sql:
            result.scalar_one_or_none.return_value = next(iter(jobs.values()), None)
        else:
            result.scalar_one_or_none.return_value = None
        return result

    session.add.side_effect = _add
    session.flush = AsyncMock()
    session.refresh.side_effect = _refresh
    session.execute.side_effect = _execute
    return session


@pytest.mark.asyncio
async def test_dataset_validation_and_worker_completion() -> None:
    datasets: dict[UUID, TrainingDataset] = {}
    jobs: dict[UUID, TrainingJob] = {}
    session = _make_session(datasets, jobs)
    queue = _MemoryJobQueue()
    service = TrainingService(session, queue)
    user_id = uuid4()

    with pytest.raises(DatasetValidationError):
        await service.register_dataset(
            user_id=user_id,
            payload=DatasetRegisterRequest(
                name="Bad Dataset",
                storage_uri="s3://nexus-artifacts/bad.jsonl",
                samples=[{"only_prompt": "missing completion"}],
            ),
        )

    ds_resp = await service.register_dataset(
        user_id=user_id,
        payload=DatasetRegisterRequest(
            name="Instruction Tuning v1",
            storage_uri="s3://nexus-artifacts/train_v1.jsonl",
            samples=[
                {"instruction": "Explain asyncpg", "output": "Async PostgreSQL driver for Python."},
                {"instruction": "What is QLoRA?", "output": "4-bit quantized LoRA fine-tuning."},
            ],
        ),
    )
    assert ds_resp.is_validated is True
    assert ds_resp.sample_count == 2

    job_resp = await service.submit_job(
        user_id=user_id,
        payload=TrainingJobCreate(
            dataset_id=ds_resp.id,
            base_model="meta-llama/Llama-3.1-8B",
            method=FineTuneMethod.QLORA,
            hyperparameters=Hyperparameters(epochs=2, batch_size=4, learning_rate=2e-4),
        ),
    )
    assert job_resp.status == JobStatus.QUEUED
    assert len(queue.enqueued) == 1

    queued_id = await queue.dequeue_job()
    assert queued_id is not None

    completed = await process_single_training_job(
        session=session,
        queue=queue,
        job_id=queued_id,
    )
    assert completed is not None
    assert completed.status == JobStatus.COMPLETED.value
    assert completed.progress_pct == 100
    assert completed.artifact_uri is not None
    history = completed.metrics.get("history", [])
    assert isinstance(history, list)
    assert len(history) == 2

@pytest.mark.asyncio
async def test_worker_respects_cancellation_request() -> None:
    datasets: dict[UUID, TrainingDataset] = {}
    jobs: dict[UUID, TrainingJob] = {}
    session = _make_session(datasets, jobs)
    queue = _MemoryJobQueue()
    service = TrainingService(session, queue)
    user_id = uuid4()

    ds = await service.register_dataset(
        user_id=user_id,
        payload=DatasetRegisterRequest(
            name="Cancel Test Set",
            storage_uri="s3://nexus-artifacts/cancel.jsonl",
            samples=[{"prompt": "Hello", "completion": "Hi"}],
        ),
    )
    job = await service.submit_job(
        user_id=user_id,
        payload=TrainingJobCreate(
            dataset_id=ds.id,
            base_model="mistralai/Mistral-7B-v0.3",
            method=FineTuneMethod.LORA,
            hyperparameters=Hyperparameters(epochs=4),
        ),
    )

    await service.cancel_job(user_id=user_id, job_id=job.id)
    processed = await process_single_training_job(session=session, queue=queue, job_id=job.id)
    assert processed is not None
    assert processed.status == JobStatus.CANCELLED.value
