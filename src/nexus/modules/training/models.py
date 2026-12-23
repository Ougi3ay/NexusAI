from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nexus.shared.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from nexus.modules.auth.models import User


class Dataset(Base, TimestampMixin):
    """Tenant-scoped fine-tuning or evaluation dataset."""

    __tablename__ = "training_datasets"
    __table_args__ = (
        Index("ix_training_datasets_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    format: Mapped[str] = mapped_column(String(32), default="jsonl", nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)

    user: Mapped["User"] = relationship()
    jobs: Mapped[list["TrainingJob"]] = relationship(back_populates="dataset")


class TrainingJob(Base, TimestampMixin):
    """Asynchronous fine-tuning or evaluation job."""

    __tablename__ = "training_jobs"
    __table_args__ = (
        Index("ix_training_jobs_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("training_datasets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    base_model: Mapped[str] = mapped_column(String(128), nullable=False)
    method: Mapped[str] = mapped_column(String(32), default="sft", nullable=False)  # sft | dpo | eval
    status: Mapped[str] = mapped_column(
        String(32),
        default="queued",
        nullable=False,
    )  # queued | running | completed | failed | cancelled
    hyperparams_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    metrics_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped["User"] = relationship()
    dataset: Mapped[Dataset] = relationship(back_populates="jobs")