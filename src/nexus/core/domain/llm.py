from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, Field


class ProviderType(StrEnum):
    OPENAI = "openai"
    GEMINI = "gemini"
    ANTHROPIC = "anthropic"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"
    HUGGINGFACE = "huggingface"


class ModelCapabilities(BaseModel):
    """Declared capabilities for a registered model."""

    streaming: bool = True
    tool_calling: bool = True
    vision: bool = False
    structured_output: bool = True
    context_window: int = Field(default=128_000, ge=1024)


class ChatTurn(BaseModel):
    """Provider-agnostic chat message."""

    role: str = Field(pattern="^(system|user|assistant|tool)$")
    content: str = Field(min_length=1)


class CompletionRequest(BaseModel):
    """Runtime request sent through the ModelRouter."""

    model_id: UUID | None = None
    model_identifier: str | None = None
    messages: list[ChatTurn] = Field(min_length=1)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2048, ge=1, le=128_000)
    timeout_seconds: float = Field(default=30.0, gt=1.0, le=300.0)
    max_retries: int = Field(default=2, ge=0, le=5)


class UsageSummary(BaseModel):
    """Token counts and calculated USD cost for a single LLM invocation."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cost_usd: Decimal = Decimal("0")


class CompletionResult(BaseModel):
    """Normalized non-streaming LLM response."""

    content: str
    provider: ProviderType
    model_identifier: str
    model_id: UUID
    used_fallback: bool = False
    usage: UsageSummary
