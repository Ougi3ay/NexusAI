import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from nexus.modules.agent.deps import get_checkpointer
from nexus.modules.training.deps import get_training_queue
from nexus.modules.training.repository import TrainingRepository
from nexus.modules.training.service import TrainingService
from nexus.shared.config import get_settings
from nexus.shared.db.session import dispose_engine, get_session_factory


async def _training_worker_loop(stop_event: asyncio.Event) -> None:
    """Background dequeue loop for queued training jobs."""
    queue = get_training_queue()
    session_factory = get_session_factory()

    while not stop_event.is_set():
        job_id = await queue.dequeue(timeout_seconds=1.0)
        if job_id is None:
            continue

        try:
            async with session_factory() as session:
                service = TrainingService(
                    repo=TrainingRepository(session),
                    queue=queue,
                )
                await service.execute_queued_job(job_id)
                await session.commit()
        except Exception as exc:
            logger.exception("Training worker failed for job %s: %s", job_id, exc)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings = get_settings()
    checkpointer = get_checkpointer()
    setup_fn = getattr(checkpointer, "setup", None)
    if callable(setup_fn):
        await setup_fn()

    stop_event = asyncio.Event()
    worker_task: asyncio.Task[None] | None = None
    if getattr(settings, "enable_training_worker", False):
        worker_task = asyncio.create_task(_training_worker_loop(stop_event))

    try:
        yield
    finally:
        stop_event.set()
        if worker_task is not None:
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass
        await dispose_engine()