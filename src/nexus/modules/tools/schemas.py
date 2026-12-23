from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ToolSpec(BaseModel):
    """Schema exposed to the LLM via bind_tools() and the UI."""

    name: str = Field(min_length=1, max_length=64, pattern="^[a-zA-Z0-9_]+$")
    description: str = Field(min_length=1, max_length=512)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = False
    timeout_seconds: float = Field(default=15.0, gt=0.1, le=120.0)


class ToolCallRequest(BaseModel):
    """Runtime invocation payload."""

    name: str = Field(min_length=1, max_length=64)
    arguments: dict[str, Any] = Field(default_factory=dict)
    run_id: UUID | None = None


class ToolCallResult(BaseModel):
    """Normalized tool execution result (safe to serialize into ToolMessage)."""

    tool_name: str
    ok: bool
    output: Any = None
    error: str | None = None
    duration_ms: int = 0


class ToolDefinitionResponse(BaseModel):
    id: UUID
    name: str
    description: str
    input_schema: dict[str, Any]
    requires_approval: bool
    is_active: bool
    created_at: datetime