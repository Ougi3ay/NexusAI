from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    default_model_id: UUID | None = None
    system_prompt: str | None = None
    metadata: dict[str, object] = Field(default_factory=dict)


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    default_model_id: UUID | None = None
    system_prompt: str | None = None


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str | None
    default_model_id: UUID | None
    system_prompt: str | None
    created_at: datetime
    updated_at: datetime


class MessageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: str
    content: str
    model_id: UUID | None
    prompt_tokens: int
    completion_tokens: int
    cost_usd: Decimal
    created_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[MessageItem] = Field(default_factory=list)


class SendMessageRequest(BaseModel):
    content: str = Field(min_length=1)
    model_id: UUID | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1, le=128_000)
    max_context_tokens: int = Field(default=8_192, ge=256, le=200_000)


class SendMessageResponse(BaseModel):
    conversation_id: UUID
    user_message: MessageItem
    assistant_message: MessageItem
    used_fallback: bool = False
