from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.training.models import Dataset, TrainingJob


class TrainingRepository:
    """Data-access layer for training datasets and jobs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_dataset_by_checksum(
        self,
        user_id: uuid.UUID,
        checksum_sha256: str,
    ) -> Dataset | None:
        stmt = select(Dataset).where(
            Dataset.user_id == user_id,
            Dataset.checksum_sha256 == checksum_sha256,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_dataset(
        self,
        *,
        user_id: uuid.UUID,
        name: str,
        fmt: str,
        row_count: int,
        checksum_sha256: str,
        storage_uri: str | None,
        metadata_json: dict[str, Any],
    ) -> Dataset:
        dataset = Dataset(
            user_id=user_id,
            name=name,
            format=fmt,
            row_count=row_count,
            checksum_sha256=checksum_sha256,
            storage_uri=storage_uri,
            metadata_json=metadata_json,
        )
        self.session.add(dataset)
        await self.session.flush()
        return dataset

    async def get_dataset(self, user_id: uuid.UUID, dataset_id: uuid.UUID) -> Dataset | None:
        stmt = select(Dataset).where(Dataset.id == dataset_id, Dataset.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_datasets(self, user_id: uuid.UUID) -> list[Dataset]:
        stmt = (
            select(Dataset)
            .where(Dataset.user_id == user_id)
            .order_by(desc(Dataset.created_at))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_job(
        self,
        *,
        user_id: uuid.UUID,
        dataset_id: uuid.UUID,
        base_model: str,
        method: str,
        hyperparams_json: dict[str, Any],
    ) -> TrainingJob:
        job = TrainingJob(
            user_id=user_id,
            dataset_id=dataset_id,
            base_model=base_model,
            method=method,
            status="queued",
            hyperparams_json=hyperparams_json,
        )
        self.session.add(job)
        await self.session.flush()
        return job

    async def get_job(self, user_id: uuid.UUID, job_id: uuid.UUID) -> TrainingJob | None:
        stmt = select(TrainingJob).where(
            TrainingJob.id == job_id,
            TrainingJob.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_job_by_id(self, job_id: uuid.UUID) -> TrainingJob | None:
        return await self.session.get(TrainingJob, job_id)

    async def list_jobs(self, user_id: uuid.UUID, *, limit: int = 50) -> list[TrainingJob]:
        stmt = (
            select(TrainingJob)
            .where(TrainingJob.user_id == user_id)
            .order_by(desc(TrainingJob.created_at))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_job_status(
        self,
        job: TrainingJob,
        *,
        status: str,
        metrics_json: dict[str, Any] | None = None,
        error_message: str | None = None,
        started_at: datetime | None = None,
        ended_at: datetime | None = None,
    ) -> TrainingJob:
        job.status = status
        if metrics_json is not None:
            job.metrics_json = metrics_json
        job.error_message = error_message
        if started_at is not None:
            job.started_at = started_at
        if ended_at is not None:
            job.ended_at = ended_at
        await self.session.flush()
        return job