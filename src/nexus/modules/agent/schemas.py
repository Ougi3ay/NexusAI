from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from nexus.modules.models.schemas import ChatTurn, ToolCall
from nexus.modules.rag.schemas import Citation


class AgentRunRequest(BaseModel):
    thread_id: str | None = Field(default=None, max_length=128)
    messages: list[ChatTurn] = Field(min_length=1)
    model_id: UUID | None = None
    model_identifier: str | None = None
    tool_names: list[str] | None = None
    auto_bind_tools: bool = True
    max_steps: int = Field(default=8, ge=1, le=25)
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=1, le=128_000)


class AgentResumeRequest(BaseModel):
    thread_id: str = Field(min_length=1, max_length=128)
    approved: bool
    note: str | None = Field(default=None, max_length=500)


class InterruptPayload(BaseModel):
    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any]
    reason: str


class AgentRunResponse(BaseModel):
    run_id: UUID
    thread_id: str
    status: Literal["running", "interrupted", "completed", "failed"]
    output: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    interrupt: InterruptPayload | None = None
    error: str | None = None
    created_at: datetime
    ended_at: datetime | None = None