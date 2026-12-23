from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.training.deps import get_training_service
from nexus.modules.training.schemas import (
    CreateDatasetRequest,
    DatasetResponse,
    StartTrainingJobRequest,
    TrainingJobResponse,
)
from nexus.modules.training.service import (
    DatasetNotFoundError,
    TrainingJobNotFoundError,
    TrainingService,
)

router = APIRouter(prefix="/api/v1/training", tags=["training"])


@router.post("/datasets", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
async def create_dataset(
    body: CreateDatasetRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TrainingService, Depends(get_training_service)],
) -> DatasetResponse:
    return await service.create_dataset(user_id=current_user.id, req=body)


@router.get("/datasets", response_model=list[DatasetResponse])
async def list_datasets(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TrainingService, Depends(get_training_service)],
) -> list[DatasetResponse]:
    return await service.list_datasets(current_user.id)


@router.post("/jobs", response_model=TrainingJobResponse, status_code=status.HTTP_201_CREATED)
async def start_job(
    body: StartTrainingJobRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TrainingService, Depends(get_training_service)],
) -> TrainingJobResponse:
    try:
        return await service.start_job(user_id=current_user.id, req=body)
    except DatasetNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/jobs", response_model=list[TrainingJobResponse])
async def list_jobs(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TrainingService, Depends(get_training_service)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[TrainingJobResponse]:
    return await service.list_jobs(current_user.id, limit=limit)


@router.get("/jobs/{job_id}", response_model=TrainingJobResponse)
async def get_job(
    job_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TrainingService, Depends(get_training_service)],
) -> TrainingJobResponse:
    try:
        return await service.get_job(user_id=current_user.id, job_id=job_id)
    except TrainingJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/jobs/{job_id}/cancel", response_model=TrainingJobResponse)
async def cancel_job(
    job_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[TrainingService, Depends(get_training_service)],
) -> TrainingJobResponse:
    try:
        return await service.cancel_job(user_id=current_user.id, job_id=job_id)
    except TrainingJobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc