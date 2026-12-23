from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class DatasetSample(BaseModel):
    prompt: str = Field(min_length=1)
    completion: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateDatasetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    format: Literal["jsonl"] = "jsonl"
    samples: list[DatasetSample] = Field(min_length=1, max_length=10_000)
    storage_uri: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetResponse(BaseModel):
    id: UUID
    name: str
    format: str
    row_count: int
    checksum_sha256: str
    storage_uri: str | None
    created_at: datetime


class StartTrainingJobRequest(BaseModel):
    dataset_id: UUID
    base_model: str = Field(min_length=1, max_length=128)
    method: Literal["sft", "dpo", "eval"] = "sft"
    hyperparameters: dict[str, Any] = Field(default_factory=dict)


class TrainingJobResponse(BaseModel):
    id: UUID
    dataset_id: UUID
    base_model: str
    method: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    hyperparameters: dict[str, Any]
    metrics: dict[str, Any]
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None