import asyncio
from collections.abc import Awaitable, Callable
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.training.models import TrainingDataset, TrainingJob
from nexus.modules.training.queue import JobQueue
from nexus.modules.training.schemas import JobStatus


class TrainerBackend(Protocol):
    async def run_epoch(
        self,
        *,
        job: TrainingJob,
        dataset: TrainingDataset,
        epoch: int,
        total_epochs: int,
    ) -> dict[str, float]: ...

    async def package_artifact(self, *, job: TrainingJob) -> str: ...


class SimulatedTrainerBackend:
    """Lightweight deterministic trainer backend used when GPU/PEFT runtime is not attached."""

    async def run_epoch(
        self,
        *,
        job: TrainingJob,
        dataset: TrainingDataset,
        epoch: int,
        total_epochs: int,
    ) -> dict[str, float]:
        await asyncio.sleep(0.01)
        train_loss = round(1.5 / (epoch + 0.5), 4)
        eval_loss = round(train_loss * 1.08, 4)
        return {
            "epoch": float(epoch),
            "train_loss": train_loss,
            "eval_loss": eval_loss,
            "samples_processed": float(dataset.sample_count),
        }

    async def package_artifact(self, *, job: TrainingJob) -> str:
        return f"s3://nexus-artifacts/adapters/{job.user_id}/{job.id}/adapter_model.safetensors"


def _resolve_total_epochs(hyperparameters: dict[str, object]) -> int:
    raw_epochs = hyperparameters.get("epochs", 3)
    if isinstance(raw_epochs, bool):
        return max(1, int(raw_epochs))
    if isinstance(raw_epochs, (int, float, str)):
        return max(1, int(raw_epochs))
    return 3


async def process_single_training_job(
    *,
    session: AsyncSession,
    queue: JobQueue,
    job_id: UUID,
    backend: TrainerBackend | None = None,
) -> TrainingJob | None:
    """Execute a queued TrainingJob across epochs with cancellation and metric persistence."""
    trainer = backend or SimulatedTrainerBackend()
    job = (
        await session.execute(select(TrainingJob).where(TrainingJob.id == job_id))
    ).scalar_one_or_none()
    if job is None or job.status in (JobStatus.CANCELLED.value, JobStatus.COMPLETED.value):
        return job

    dataset = (
        await session.execute(select(TrainingDataset).where(TrainingDataset.id == job.dataset_id))
    ).scalar_one_or_none()
    if dataset is None or not dataset.is_validated:
        job.status = JobStatus.FAILED.value
        job.error_message = "Associated dataset is missing or unvalidated"
        await session.flush()
        return job

    job.status = JobStatus.RUNNING.value
    job.progress_pct = 0
    await session.flush()

    total_epochs = _resolve_total_epochs(job.hyperparameters)
    epoch_history: list[dict[str, float]] = []

    try:
        for epoch in range(1, total_epochs + 1):
            if await queue.is_cancel_requested(job.id):
                job.status = JobStatus.CANCELLED.value
                await session.flush()
                return job

            epoch_metrics = await trainer.run_epoch(
                job=job,
                dataset=dataset,
                epoch=epoch,
                total_epochs=total_epochs,
            )
            epoch_history.append(epoch_metrics)
            job.progress_pct = int((epoch / total_epochs) * 90)
            job.metrics = {
                "latest": epoch_metrics,
                "history": epoch_history,
            }
            await session.flush()

        artifact_uri = await trainer.package_artifact(job=job)
        job.artifact_uri = artifact_uri
        job.progress_pct = 100
        job.status = JobStatus.COMPLETED.value
        await session.flush()
        return job
    except Exception as exc:
        job.status = JobStatus.FAILED.value
        job.error_message = str(exc)
        await session.flush()
        return job


async def worker_loop(
    *,
    session_factory: Callable[[], Awaitable[AsyncSession]],
    queue: JobQueue,
    stop_event: asyncio.Event,
    backend: TrainerBackend | None = None,
) -> None:
    """Continuously poll the Redis training queue until stop_event is set."""
    while not stop_event.is_set():
        job_id = await queue.dequeue_job(timeout_seconds=1)
        if job_id is None:
            continue
        session = await session_factory()
        try:
            await process_single_training_job(
                session=session,
                queue=queue,
                job_id=job_id,
                backend=backend,
            )
            await session.commit()
        finally:
            await session.close()
