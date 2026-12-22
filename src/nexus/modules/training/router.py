from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.training.queue import JobQueue, RedisJobQueue
from nexus.modules.training.schemas import (
    DatasetRegisterRequest,
    DatasetResponse,
    TrainingJobCreate,
    TrainingJobResponse,
)
from nexus.modules.training.service import (
    DatasetValidationError,
    TrainingResourceNotFoundError,
    TrainingService,
)
from nexus.shared.config import get_settings
from nexus.shared.db.session import get_db_session

router = APIRouter(prefix="/training", tags=["training"])


async def get_job_queue() -> AsyncIterator[JobQueue]:
    """Provide a Redis-backed JobQueue instance and close the client on teardown."""
    settings = get_settings()
    redis_url = str(getattr(settings, "redis_url", "redis://localhost:6379/0"))
    client = Redis.from_url(redis_url)
    try:
        yield RedisJobQueue(client)
    finally:
        await client.aclose()


@router.post("/datasets", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def register_dataset(
    payload: DatasetRegisterRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    queue: Annotated[JobQueue, Depends(get_job_queue)],
) -> DatasetResponse:
    service = TrainingService(session, queue)
    try:
        return await service.register_dataset(user_id=current_user.id, payload=payload)
    except DatasetValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post("/jobs", response_model=TrainingJobResponse, status_code=status.HTTP_201_CREATED)
async def submit_training_job(
    payload: TrainingJobCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    queue: Annotated[JobQueue, Depends(get_job_queue)],
) -> TrainingJobResponse:
    service = TrainingService(session, queue)
    try:
        return await service.submit_job(user_id=current_user.id, payload=payload)
    except TrainingResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/jobs/{job_id}", response_model=TrainingJobResponse)
async def get_training_job(
    job_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    queue: Annotated[JobQueue, Depends(get_job_queue)],
) -> TrainingJobResponse:
    service = TrainingService(session, queue)
    try:
        return await service.get_job(user_id=current_user.id, job_id=job_id)
    except TrainingResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/jobs/{job_id}/cancel", response_model=TrainingJobResponse)
async def cancel_training_job(
    job_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    queue: Annotated[JobQueue, Depends(get_job_queue)],
) -> TrainingJobResponse:
    service = TrainingService(session, queue)
    try:
        return await service.cancel_job(user_id=current_user.id, job_id=job_id)
    except TrainingResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
