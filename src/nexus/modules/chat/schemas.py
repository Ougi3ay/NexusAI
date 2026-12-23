from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from nexus.modules.agent.schemas import InterruptPayload
from nexus.modules.models.schemas import ToolCall
from nexus.modules.rag.schemas import Citation


class CreateConversationRequest(BaseModel):
    title: str = Field(default="New Chat", min_length=1, max_length=255)
    model_id: UUID | None = None


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1)
    model_id: UUID | None = None
    model_identifier: str | None = None
    tool_names: list[str] | None = None
    auto_bind_tools: bool = True
    temperature: float = Field(default=0.3, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=1, le=128_000)
    use_agent: bool = True


class ResumeChatRequest(BaseModel):
    approved: bool
    note: str | None = Field(default=None, max_length=500)


class MessageResponse(BaseModel):
    id: UUID
    seq: int
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    created_at: datetime


class ConversationResponse(BaseModel):
    id: UUID
    title: str
    thread_id: str
    model_id: UUID | None
    status: str
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse] = Field(default_factory=list)


class SendMessageResponse(BaseModel):
    conversation: ConversationResponse
    user_message: MessageResponse
    assistant_message: MessageResponse
    interrupt: InterruptPayload | None = None
    extra_metadata: dict[str, Any] = Field(default_factory=dict)