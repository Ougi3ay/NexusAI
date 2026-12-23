from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class StartRunRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    trace_id: str | None = Field(default=None, max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RecordSpanRequest(BaseModel):
    run_id: UUID
    parent_span_id: UUID | None = None
    kind: Literal["llm", "tool", "retrieval", "hitl", "custom"] = "custom"
    name: str = Field(min_length=1, max_length=128)
    status: Literal["ok", "error"] = "ok"
    duration_ms: int = Field(default=0, ge=0)
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    cost_usd: Decimal = Decimal("0")
    attributes: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None


class SpanResponse(BaseModel):
    id: UUID
    run_id: UUID
    parent_span_id: UUID | None
    kind: str
    name: str
    status: str
    duration_ms: int
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal
    error_message: str | None
    created_at: datetime


class RunSummaryResponse(BaseModel):
    id: UUID
    trace_id: str
    name: str
    status: str
    duration_ms: int
    total_tokens: int
    cost_usd: Decimal
    error_message: str | None
    created_at: datetime
    ended_at: datetime | None


class MetricsSummaryResponse(BaseModel):
    runs_total: int
    error_runs: int
    error_rate: float
    avg_duration_ms: float
    total_tokens: int
    total_cost_usd: Decimal