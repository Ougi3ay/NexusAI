from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from nexus.modules.observability.service import ObservabilityService, log_event
from nexus.modules.training.models import Dataset, TrainingJob
from nexus.modules.training.queue import TrainingQueue
from nexus.modules.training.repository import TrainingRepository
from nexus.modules.training.schemas import (
    CreateDatasetRequest,
    DatasetResponse,
    StartTrainingJobRequest,
    TrainingJobResponse,
)


class DatasetNotFoundError(LookupError):
    """Raised when a dataset does not exist for the user."""


class TrainingJobNotFoundError(LookupError):
    """Raised when a training job does not exist for the user."""


class TrainingService:
    """Application service for dataset registration, job queueing, and status transitions."""

    def __init__(
        self,
        *,
        repo: TrainingRepository,
        queue: TrainingQueue,
        observability: ObservabilityService | None = None,
    ) -> None:
        self.repo = repo
        self.queue = queue
        self.observability = observability

    def _to_dataset_response(self, row: Dataset) -> DatasetResponse:
        return DatasetResponse(
            id=row.id,
            name=row.name,
            format=row.format,
            row_count=row.row_count,
            checksum_sha256=row.checksum_sha256,
            storage_uri=row.storage_uri,
            created_at=row.created_at,
        )

    def _to_job_response(self, row: TrainingJob) -> TrainingJobResponse:
        return TrainingJobResponse(
            id=row.id,
            dataset_id=row.dataset_id,
            base_model=row.base_model,
            method=row.method,
            status=row.status,  # type: ignore[arg-type]
            hyperparameters=dict(row.hyperparams_json or {}),
            metrics=dict(row.metrics_json or {}),
            error_message=row.error_message,
            created_at=row.created_at,
            started_at=row.started_at,
            ended_at=row.ended_at,
        )

    async def create_dataset(
        self,
        *,
        user_id: uuid.UUID,
        req: CreateDatasetRequest,
    ) -> DatasetResponse:
        serialized = "\n".join(
            json.dumps(s.model_dump(mode="json"), sort_keys=True) for s in req.samples
        )
        checksum = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        existing = await self.repo.get_dataset_by_checksum(user_id, checksum)
        if existing is not None:
            return self._to_dataset_response(existing)

        row = await self.repo.create_dataset(
            user_id=user_id,
            name=req.name,
            fmt=req.format,
            row_count=len(req.samples),
            checksum_sha256=checksum,
            storage_uri=req.storage_uri,
            metadata_json=dict(req.metadata),
        )
        log_event("training.dataset.created", dataset_id=str(row.id), rows=row.row_count)
        return self._to_dataset_response(row)

    async def list_datasets(self, user_id: uuid.UUID) -> list[DatasetResponse]:
        rows = await self.repo.list_datasets(user_id)
        return [self._to_dataset_response(r) for r in rows]

    async def start_job(
        self,
        *,
        user_id: uuid.UUID,
        req: StartTrainingJobRequest,
    ) -> TrainingJobResponse:
        dataset = await self.repo.get_dataset(user_id, req.dataset_id)
        if dataset is None:
            raise DatasetNotFoundError("Dataset not found")

        job = await self.repo.create_job(
            user_id=user_id,
            dataset_id=dataset.id,
            base_model=req.base_model,
            method=req.method,
            hyperparams_json=dict(req.hyperparameters),
        )
        await self.queue.enqueue(job.id)
        log_event(
            "training.job.queued",
            job_id=str(job.id),
            dataset_id=str(dataset.id),
            method=req.method,
        )
        return self._to_job_response(job)

    async def list_jobs(self, user_id: uuid.UUID, *, limit: int = 50) -> list[TrainingJobResponse]:
        rows = await self.repo.list_jobs(user_id, limit=limit)
        return [self._to_job_response(r) for r in rows]

    async def get_job(self, user_id: uuid.UUID, job_id: uuid.UUID) -> TrainingJobResponse:
        job = await self.repo.get_job(user_id, job_id)
        if job is None:
            raise TrainingJobNotFoundError("Training job not found")
        return self._to_job_response(job)

    async def cancel_job(self, user_id: uuid.UUID, job_id: uuid.UUID) -> TrainingJobResponse:
        job = await self.repo.get_job(user_id, job_id)
        if job is None:
            raise TrainingJobNotFoundError("Training job not found")
        if job.status in ("queued", "running"):
            await self.repo.update_job_status(
                job,
                status="cancelled",
                ended_at=datetime.now(UTC),
            )
        return self._to_job_response(job)

    async def execute_queued_job(self, job_id: uuid.UUID) -> TrainingJobResponse:
        job = await self.repo.get_job_by_id(job_id)
        if job is None:
            raise TrainingJobNotFoundError(f"Training job {job_id} not found")
        if job.status == "cancelled":
            return self._to_job_response(job)

        started_at = datetime.now(UTC)
        await self.repo.update_job_status(job, status="running", started_at=started_at)

        try:
            dataset = await self.repo.get_dataset(job.user_id, job.dataset_id)
            samples_count = dataset.row_count if dataset is not None else 0
            # Placeholder deterministic eval/SFT summary; swap for external trainer/runner.
            metrics: dict[str, Any] = {
                "samples_evaluated": samples_count,
                "loss": 0.0,
                "runner": "dry_run",
            }
            await self.repo.update_job_status(
                job,
                status="completed",
                metrics_json=metrics,
                ended_at=datetime.now(UTC),
            )
            log_event("training.job.completed", job_id=str(job.id), metrics=metrics)
        except Exception as exc:
            await self.repo.update_job_status(
                job,
                status="failed",
                error_message=str(exc),
                ended_at=datetime.now(UTC),
            )
            log_event("training.job.failed", job_id=str(job.id), error=str(exc))
            raise

        return self._to_job_response(job)