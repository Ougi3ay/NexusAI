from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field


class FineTuneMethod(StrEnum):
    LORA = "lora"
    QLORA = "qlora"
    FULL = "full"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Hyperparameters(BaseModel):
    epochs: int = Field(default=3, ge=1, le=50)
    batch_size: int = Field(default=4, ge=1, le=128)
    learning_rate: float = Field(default=2e-4, gt=0.0, le=1.0)
    lora_r: int = Field(default=16, ge=4, le=256)
    lora_alpha: int = Field(default=32, ge=8, le=512)
    lora_dropout: float = Field(default=0.05, ge=0.0, le=0.5)
    max_seq_length: int = Field(default=2048, ge=128, le=32_768)


class DatasetRegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    storage_uri: str = Field(min_length=1)
    samples: list[dict[str, str]] = Field(
        min_length=1,
        description="List of instruction/output or prompt/completion pairs to validate",
    )


class DatasetResponse(BaseModel):
    id: UUID
    name: str
    format: str
    storage_uri: str
    sample_count: int
    is_validated: bool
    validation_summary: dict[str, object]
    created_at: datetime


class TrainingJobCreate(BaseModel):
    dataset_id: UUID
    base_model: str = Field(min_length=1, max_length=128)
    method: FineTuneMethod = FineTuneMethod.QLORA
    hyperparameters: Hyperparameters = Field(default_factory=Hyperparameters)


class TrainingJobResponse(BaseModel):
    id: UUID
    dataset_id: UUID
    base_model: str
    method: FineTuneMethod
    status: JobStatus
    progress_pct: int
    hyperparameters: dict[str, object]
    metrics: dict[str, object]
    artifact_uri: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
