from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.observability.deps import get_observability_service
from nexus.modules.observability.service import ObservabilityService
from nexus.modules.training.queue import InMemoryTrainingQueue, TrainingQueue
from nexus.modules.training.repository import TrainingRepository
from nexus.modules.training.service import TrainingService
from nexus.shared.db.session import get_db_session


@lru_cache
def get_training_queue() -> TrainingQueue:
    """In-memory FIFO queue by default; swap for RedisTrainingQueue when redis_url is configured."""
    return InMemoryTrainingQueue()


def get_training_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> TrainingRepository:
    return TrainingRepository(session)


def get_training_service(
    repo: Annotated[TrainingRepository, Depends(get_training_repository)],
    queue: Annotated[TrainingQueue, Depends(get_training_queue)],
    observability: Annotated[ObservabilityService, Depends(get_observability_service)],
) -> TrainingService:
    return TrainingService(repo=repo, queue=queue, observability=observability)