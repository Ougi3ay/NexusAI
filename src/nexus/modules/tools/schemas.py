from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

ToolExecutionStatus = Literal[
    "success",
    "denied",
    "timeout",
    "error",
    "approval_required",
]


class ToolRiskLevel(StrEnum):
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    ADMIN = "admin"


class ToolPermissionPolicy(BaseModel):
    """Access control and human-approval policy for a tool."""

    allowed_roles: list[str] = Field(default_factory=lambda: ["user", "developer", "admin"])
    risk_level: ToolRiskLevel = ToolRiskLevel.READ
    requires_approval: bool = False


class ToolMetadata(BaseModel):
    """Public descriptor exposed by the ToolRegistry."""

    name: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    permission_policy: ToolPermissionPolicy
    timeout_seconds: float


class ToolExecutionRequest(BaseModel):
    """Request to execute a registered tool."""

    tool_name: str = Field(min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)
    timeout_seconds: float | None = Field(default=None, gt=0.1, le=120.0)
    approved: bool = False


class ToolExecutionResult(BaseModel):
    """Normalized outcome of a tool call."""

    tool_name: str
    status: ToolExecutionStatus
    output: dict[str, Any] | None = None
    error: str | None = None
    audit_log_id: UUID | None = None
