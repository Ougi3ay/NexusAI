from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.core.domain.training import (
    DatasetRegisterRequest,
    DatasetResponse,
    FineTuneMethod,
    JobStatus,
    TrainingJobCreate,
    TrainingJobResponse,
)
from nexus.infrastructure.db.models import TrainingDataset, TrainingJob
from nexus.infrastructure.workers.queue import JobQueue


class DatasetValidationError(ValueError):
    """Raised when a training dataset fails schema validation."""


class TrainingResourceNotFoundError(LookupError):
    """Raised when a dataset or training job is not found for the user."""


def _to_dataset_response(ds: TrainingDataset) -> DatasetResponse:
    return DatasetResponse(
        id=ds.id,
        name=ds.name,
        format=ds.format,
        storage_uri=ds.storage_uri,
        sample_count=ds.sample_count,
        is_validated=ds.is_validated,
        validation_summary=ds.validation_summary,
        created_at=ds.created_at,
    )


def _to_job_response(job: TrainingJob) -> TrainingJobResponse:
    return TrainingJobResponse(
        id=job.id,
        dataset_id=job.dataset_id,
        base_model=job.base_model,
        method=FineTuneMethod(job.method),
        status=JobStatus(job.status),
        progress_pct=job.progress_pct,
        hyperparameters=job.hyperparameters,
        metrics=job.metrics,
        artifact_uri=job.artifact_uri,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


class TrainingService:
    """Manages fine-tuning datasets and asynchronous worker job lifecycles."""

    def __init__(self, session: AsyncSession, queue: JobQueue) -> None:
        self._session = session
        self._queue = queue

    async def register_dataset(
        self, *, user_id: UUID, payload: DatasetRegisterRequest
    ) -> DatasetResponse:
        valid_pairs = 0
        for idx, sample in enumerate(payload.samples):
            has_inst = bool(sample.get("instruction", "").strip()) and bool(
                sample.get("output", "").strip()
            )
            has_prompt = bool(sample.get("prompt", "").strip()) and bool(
                sample.get("completion", "").strip()
            )
            if not (has_inst or has_prompt):
                raise DatasetValidationError(
                    f"Sample at index {idx} must provide non-empty instruction/output or "
                    "prompt/completion keys"
                )
            valid_pairs += 1

        dataset = TrainingDataset(
            user_id=user_id,
            name=payload.name,
            format="jsonl",
            storage_uri=payload.storage_uri,
            sample_count=valid_pairs,
            is_validated=True,
            validation_summary={"valid_samples": valid_pairs, "invalid_samples": 0},
        )
        self._session.add(dataset)
        await self._session.flush()
        await self._session.refresh(dataset)
        return _to_dataset_response(dataset)

    async def submit_job(
        self, *, user_id: UUID, payload: TrainingJobCreate
    ) -> TrainingJobResponse:
        ds_stmt = select(TrainingDataset).where(
            TrainingDataset.id == payload.dataset_id,
            TrainingDataset.user_id == user_id,
            TrainingDataset.is_validated.is_(True),
        )
        dataset = (await self._session.execute(ds_stmt)).scalar_one_or_none()
        if dataset is None:
            raise TrainingResourceNotFoundError("Validated training dataset not found")

        job = TrainingJob(
            user_id=user_id,
            dataset_id=dataset.id,
            base_model=payload.base_model,
            method=payload.method.value,
            status=JobStatus.QUEUED.value,
            progress_pct=0,
            hyperparameters=payload.hyperparameters.model_dump(),
            metrics={},
        )
        self._session.add(job)
        await self._session.flush()
        await self._session.refresh(job)

        await self._queue.enqueue_job(job.id)
        return _to_job_response(job)

    async def get_job(self, *, user_id: UUID, job_id: UUID) -> TrainingJobResponse:
        stmt = select(TrainingJob).where(
            TrainingJob.id == job_id,
            TrainingJob.user_id == user_id,
        )
        job = (await self._session.execute(stmt)).scalar_one_or_none()
        if job is None:
            raise TrainingResourceNotFoundError("Training job not found")
        return _to_job_response(job)

    async def cancel_job(self, *, user_id: UUID, job_id: UUID) -> TrainingJobResponse:
        stmt = select(TrainingJob).where(
            TrainingJob.id == job_id,
            TrainingJob.user_id == user_id,
        )
        job = (await self._session.execute(stmt)).scalar_one_or_none()
        if job is None:
            raise TrainingResourceNotFoundError("Training job not found")

        if job.status in (JobStatus.QUEUED.value, JobStatus.RUNNING.value):
            await self._queue.request_cancel(job.id)
            if job.status == JobStatus.QUEUED.value:
                job.status = JobStatus.CANCELLED.value
            await self._session.flush()
            await self._session.refresh(job)

        return _to_job_response(job)