from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Literal
from uuid import UUID
import uuid

from pydantic import BaseModel, Field, model_validator

class ProviderType(StrEnum):
    OPENAI = "openai"
    GEMINI = "gemini"
    ANTHROPIC = "anthropic"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"
    HUGGINGFACE = "huggingface"

@dataclass(slots=True)
class ModelConfig:
    provider: ProviderType
    model: str
    api_key: str
    base_url: str | None = None
    default_max_tokens: int = 2048
    reasoning_effort: str | None = None
    extra_headers: dict[str, str] = field(default_factory=dict)

class ModelCapabilities(BaseModel):
    streaming: bool = True
    tool_calling: bool = True
    reasoning: bool = False
    vision: bool = False
    structured_output: bool = True
    context_window: int = Field(default=128_000, ge=1024)

class ToolCall(BaseModel):
    id: str
    name: str
    arguments_json: str

class ChatTurn(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None

    @model_validator(mode="after")
    def validate_turn(self) -> "ChatTurn":
        if self.role == "tool" and not self.tool_call_id:
            raise ValueError("tool turns require tool_call_id")
        if self.role == "assistant" and not self.content and not self.tool_calls:
            raise ValueError("assistant turns require content or tool_calls")
        return self


class CompletionRequest(BaseModel):
    model_id: UUID | None = None
    model_identifier: str | None = None
    messages: list[ChatTurn] = Field(min_length=1)
    tools: list[dict[str, Any]] = Field(default_factory=list)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=1, le=128_000)
    reasoning_effort: str | None = None
    timeout_seconds: float = Field(default=60.0, gt=1.0, le=300.0)
    max_retries: int = Field(default=2, ge=0, le=5)

class UsageSummary(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0
    total_tokens: int = 0
    cost_usd: Decimal = Decimal("0")

class CompletionResult(BaseModel):
    content: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    provider: ProviderType
    model_identifier: str
    model_id: UUID | None = None
    used_fallback: bool = False
    finish_reason: str | None = None
    usage: UsageSummary = Field(default_factory=UsageSummary)


class ProviderCreateRequest(BaseModel):
    name: ProviderType
    base_url: str | None = Field(default=None, max_length=512)
    api_key: str | None = Field(default=None, max_length=2048)
    is_active: bool = True


class ProviderResponse(BaseModel):
    id: UUID
    user_id: UUID | None
    name: str
    base_url: str | None
    has_api_key: bool
    is_active: bool
    is_healthy: bool
    last_health_check: datetime | None


class ModelRegisterRequest(BaseModel):
    provider_id: UUID
    model_identifier: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    capabilities: dict[str, Any] = Field(default_factory=dict)
    input_cost_per_1k: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    output_cost_per_1k: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    fallback_model_id: UUID | None = None
    is_active: bool = True


class ModelUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    capabilities: dict[str, Any] | None = None
    input_cost_per_1k: Decimal | None = Field(default=None, ge=Decimal("0"))
    output_cost_per_1k: Decimal | None = Field(default=None, ge=Decimal("0"))
    fallback_model_id: UUID | None = None
    is_active: bool | None = None


class ModelResponse(BaseModel):
    id: UUID
    provider_id: UUID
    provider_name: str
    model_identifier: str
    display_name: str
    capabilities: dict[str, Any]
    input_cost_per_1k: Decimal
    output_cost_per_1k: Decimal
    fallback_model_id: UUID | None
    is_active: bool