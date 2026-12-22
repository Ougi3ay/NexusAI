import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.models import User
from nexus.modules.observability.models import AuditLog
from nexus.modules.tools.http_tool import (
    HttpRequestInput,
    HttpRequestOutput,
    execute_http_request,
)
from nexus.modules.tools.python_sandbox import (
    PythonSandboxInput,
    PythonSandboxOutput,
    run_python_sandbox,
)
from nexus.modules.tools.schemas import (
    ToolExecutionRequest,
    ToolExecutionResult,
    ToolMetadata,
    ToolPermissionPolicy,
    ToolRiskLevel,
)

type ToolHandler[InputT: BaseModel, OutputT: BaseModel] = Callable[
    [InputT, float], Awaitable[OutputT]
]


class ToolNotFoundError(LookupError):
    """Raised when a requested tool name is not in the registry."""


@dataclass
class RegisteredTool[InputT: BaseModel, OutputT: BaseModel]:
    name: str
    description: str
    input_model: type[InputT]
    output_model: type[OutputT]
    handler: ToolHandler[InputT, OutputT]
    permission_policy: ToolPermissionPolicy
    timeout_seconds: float = 10.0

    def to_metadata(self) -> ToolMetadata:
        return ToolMetadata(
            name=self.name,
            description=self.description,
            input_schema=self.input_model.model_json_schema(),
            output_schema=self.output_model.model_json_schema(),
            permission_policy=self.permission_policy,
            timeout_seconds=self.timeout_seconds,
        )


class ToolRegistry:
    """Dynamic tool registry enforcing schemas, RBAC permissions, timeouts, and audit logs."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._tools: dict[str, RegisteredTool[Any, Any]] = {}
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        self.register(
            RegisteredTool(
                name="python_sandbox",
                description="Execute restricted Python calculations and data analysis.",
                input_model=PythonSandboxInput,
                output_model=PythonSandboxOutput,
                handler=run_python_sandbox,
                permission_policy=ToolPermissionPolicy(
                    allowed_roles=["user", "developer", "admin"],
                    risk_level=ToolRiskLevel.EXECUTE,
                    requires_approval=False,
                ),
                timeout_seconds=5.0,
            )
        )
        self.register(
            RegisteredTool(
                name="http_request",
                description="Send a controlled HTTP GET or POST request to an external URL.",
                input_model=HttpRequestInput,
                output_model=HttpRequestOutput,
                handler=execute_http_request,
                permission_policy=ToolPermissionPolicy(
                    allowed_roles=["developer", "admin"],
                    risk_level=ToolRiskLevel.WRITE,
                    requires_approval=True,
                ),
                timeout_seconds=10.0,
            )
        )

    def register(self, tool: RegisteredTool[Any, Any]) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> list[ToolMetadata]:
        return [t.to_metadata() for t in self._tools.values()]

    async def _write_audit(
        self,
        *,
        user_id: UUID,
        tool_name: str,
        status: str,
        details: dict[str, object],
    ) -> UUID:
        log = AuditLog(
            user_id=user_id,
            action="tool.execute",
            resource_type="tool",
            resource_id=tool_name,
            status=status,
            details=details,
        )
        self._session.add(log)
        await self._session.flush()
        await self._session.refresh(log)
        return log.id

    async def execute(
        self,
        *,
        user: User,
        request: ToolExecutionRequest,
    ) -> ToolExecutionResult:
        tool = self._tools.get(request.tool_name)
        if tool is None:
            raise ToolNotFoundError(f"Tool '{request.tool_name}' is not registered")

        if user.role not in tool.permission_policy.allowed_roles:
            audit_id = await self._write_audit(
                user_id=user.id,
                tool_name=tool.name,
                status="denied",
                details={"reason": "role_not_allowed", "role": user.role},
            )
            return ToolExecutionResult(
                tool_name=tool.name,
                status="denied",
                error=f"Role '{user.role}' is not permitted to run tool '{tool.name}'",
                audit_log_id=audit_id,
            )

        if tool.permission_policy.requires_approval and not request.approved:
            audit_id = await self._write_audit(
                user_id=user.id,
                tool_name=tool.name,
                status="approval_required",
                details={"reason": "explicit_approval_required"},
            )
            return ToolExecutionResult(
                tool_name=tool.name,
                status="approval_required",
                error=f"Tool '{tool.name}' requires explicit approval before execution",
                audit_log_id=audit_id,
            )

        parsed_input = tool.input_model.model_validate(request.arguments)
        effective_timeout = request.timeout_seconds or tool.timeout_seconds

        try:
            raw_output = await asyncio.wait_for(
                tool.handler(parsed_input, effective_timeout),
                timeout=effective_timeout,
            )
            validated_output = tool.output_model.model_validate(raw_output.model_dump())
            audit_id = await self._write_audit(
                user_id=user.id,
                tool_name=tool.name,
                status="success",
                details={"timeout_seconds": effective_timeout},
            )
            return ToolExecutionResult(
                tool_name=tool.name,
                status="success",
                output=validated_output.model_dump(),
                audit_log_id=audit_id,
            )
        except TimeoutError:
            audit_id = await self._write_audit(
                user_id=user.id,
                tool_name=tool.name,
                status="timeout",
                details={"timeout_seconds": effective_timeout},
            )
            return ToolExecutionResult(
                tool_name=tool.name,
                status="timeout",
                error=f"Tool '{tool.name}' timed out after {effective_timeout}s",
                audit_log_id=audit_id,
            )
        except Exception as exc:
            audit_id = await self._write_audit(
                user_id=user.id,
                tool_name=tool.name,
                status="error",
                details={"error": str(exc)},
            )
            return ToolExecutionResult(
                tool_name=tool.name,
                status="error",
                error=str(exc),
                audit_log_id=audit_id,
            )
