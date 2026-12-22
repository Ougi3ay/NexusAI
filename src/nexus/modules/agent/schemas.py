from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class AgentRunStatus(BaseModel):
    """Status returned after invoking or resuming an agent run."""

    thread_id: str
    status: Literal["completed", "interrupted", "failed"]
    response: str | None = None
    interrupt_payload: dict[str, object] | None = None
    steps_executed: int = 0
    tokens_used: int = 0
    error: str | None = None


class AgentRunRequest(BaseModel):
    """Request to start or continue a stateful agent thread."""

    thread_id: str = Field(min_length=1, max_length=128)
    prompt: str = Field(min_length=1)
    model_id: UUID | None = None
    system_prompt: str | None = None
    max_steps: int = Field(default=6, ge=1, le=25)
    max_tokens: int = Field(default=4096, ge=64, le=128_000)
    require_approval_for_keywords: list[str] = Field(
        default_factory=lambda: ["delete all", "drop table", "transfer funds"]
    )


class AgentResumeRequest(BaseModel):
    """Payload used to resume a paused (interrupted) LangGraph run."""

    thread_id: str = Field(min_length=1, max_length=128)
    decision: bool | dict[str, object]
