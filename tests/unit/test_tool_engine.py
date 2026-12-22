import asyncio
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from pydantic import BaseModel

from nexus.modules.auth.models import User
from nexus.modules.observability.models import AuditLog
from nexus.modules.tools.http_tool import (
    DisallowedUrlError,
    HttpRequestInput,
    execute_http_request,
)
from nexus.modules.tools.python_sandbox import (
    CodeSafetyError,
    PythonSandboxInput,
    run_python_sandbox,
)
from nexus.modules.tools.registry import RegisteredTool, ToolRegistry
from nexus.modules.tools.schemas import (
    ToolExecutionRequest,
    ToolPermissionPolicy,
    ToolRiskLevel,
)


def _make_user(role: str = "user") -> User:
    return User(
        id=uuid4(),
        email=f"{role}@nexus.ai",
        hashed_password="hashed-password",
        role=role,
        is_active=True,
    )


def _make_session() -> MagicMock:
    session = MagicMock()
    session.added: list[object] = []  # type: ignore

    def _add(obj: object) -> None:
        if isinstance(obj, AuditLog) and obj.id is None:
            obj.id = uuid4()
        session.added.append(obj)

    async def _refresh(obj: object) -> None:
        if isinstance(obj, AuditLog) and obj.id is None:
            obj.id = uuid4()

    session.add.side_effect = _add
    session.flush = AsyncMock()
    session.refresh.side_effect = _refresh
    return session


@pytest.mark.asyncio
async def test_python_sandbox_calculates_result_and_blocks_unsafe_code() -> None:
    out = await run_python_sandbox(
        PythonSandboxInput(code="values = [10, 20, 30]\nresult = sum(values) / len(values)")
    )
    assert out.result == 20.0

    with pytest.raises(CodeSafetyError):
        await run_python_sandbox(PythonSandboxInput(code="import os\nresult = os.getcwd()"))


@pytest.mark.asyncio
async def test_http_tool_blocks_private_and_loopback_hosts() -> None:
    with pytest.raises(DisallowedUrlError):
        await execute_http_request(HttpRequestInput(url="http://127.0.0.1:8080/admin"))


@pytest.mark.asyncio
async def test_registry_enforces_role_approval_timeout_and_audit_log() -> None:
    session = _make_session()
    registry = ToolRegistry(session)

    # 1. Role denial on http_request (requires developer or admin)
    standard_user = _make_user(role="user")
    denied = await registry.execute(
        user=standard_user,
        request=ToolExecutionRequest(
            tool_name="http_request",
            arguments={"url": "https://example.com/data"},
            approved=True,
        ),
    )
    assert denied.status == "denied"
    assert denied.audit_log_id is not None

    # 2. Approval gate on http_request for developer without approved=True
    dev_user = _make_user(role="developer")
    needs_approval = await registry.execute(
        user=dev_user,
        request=ToolExecutionRequest(
            tool_name="http_request",
            arguments={"url": "https://example.com/data"},
            approved=False,
        ),
    )
    assert needs_approval.status == "approval_required"
    assert needs_approval.audit_log_id is not None

    # 3. Timeout enforcement on a slow custom tool
    class _SlowIn(BaseModel):
        delay: float = 1.0

    class _SlowOut(BaseModel):
        done: bool = True

    async def _slow_handler(_inp: _SlowIn, _timeout: float) -> _SlowOut:
        await asyncio.sleep(2.0)
        return _SlowOut(done=True)

    registry.register(
        RegisteredTool(
            name="slow_probe",
            description="Sleeps longer than timeout",
            input_model=_SlowIn,
            output_model=_SlowOut,
            handler=_slow_handler,
            permission_policy=ToolPermissionPolicy(
                allowed_roles=["user", "developer", "admin"],
                risk_level=ToolRiskLevel.READ,
                requires_approval=False,
            ),
            timeout_seconds=0.2,
        )
    )

    timed_out = await registry.execute(
        user=standard_user,
        request=ToolExecutionRequest(tool_name="slow_probe", arguments={"delay": 2.0}),
    )
    assert timed_out.status == "timeout"
    assert timed_out.audit_log_id is not None

    audit_entries = [obj for obj in session.added if isinstance(obj, AuditLog)]
    assert len(audit_entries) == 3
    assert [entry.status for entry in audit_entries] == ["denied", "approval_required", "timeout"]
