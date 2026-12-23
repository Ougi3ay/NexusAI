from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any

from nexus.modules.observability.service import ObservabilityService, SpanRecorder, log_event
from nexus.modules.tools.registry import (
    ToolNotFoundError,
    ToolRegistry,
    ToolValidationError,
)
from nexus.modules.tools.repository import ToolRepository
from nexus.modules.tools.schemas import ToolCallResult, ToolSpec


class ToolExecutionService:
    """Validates, times out, audits, and executes registered tools."""

    def __init__(
        self,
        repo: ToolRepository,
        registry: ToolRegistry,
        observability: ObservabilityService | None = None,
    ) -> None:
        self.repo = repo
        self.registry = registry
        self.observability = observability

    @asynccontextmanager
    async def _tool_span(
        self,
        *,
        run_id: uuid.UUID | None,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> AsyncGenerator[SpanRecorder | None]:
        if self.observability is None or run_id is None:
            yield None
            return
        async with self.observability.span(
            run_id=run_id,
            kind="tool",
            name=f"tool.{tool_name}",
            attributes={"tool_name": tool_name, "arguments": arguments},
        ) as recorder:
            yield recorder

    def list_specs(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name=t.name,
                description=t.description,
                input_schema=t.args_schema.model_json_schema(),
                requires_approval=t.requires_approval,
                timeout_seconds=t.timeout_seconds,
            )
            for t in self.registry.list_tools()
        ]

    async def execute(
        self,
        *,
        user_id: uuid.UUID,
        name: str,
        arguments: dict[str, Any],
        run_id: uuid.UUID | None = None,
    ) -> ToolCallResult:
        started = time.perf_counter()
        ok = False
        output: Any = None
        error: str | None = None

        try:
            tool = self.registry.get(name)
            async with self._tool_span(run_id=run_id, tool_name=name, arguments=arguments):
                output = await asyncio.wait_for(
                    self.registry.invoke(name, arguments),
                    timeout=tool.timeout_seconds,
                )
            ok = True
        except (ToolNotFoundError, ToolValidationError) as exc:
            error = str(exc)
        except TimeoutError:
            error = f"Tool '{name}' timed out"
        except Exception as exc:
            error = f"Tool '{name}' failed: {exc}"

        duration_ms = max(int((time.perf_counter() - started) * 1000), 0)
        output_json = output if isinstance(output, dict) else ({"value": output} if output is not None else None)

        await self.repo.log_execution(
            user_id=user_id,
            tool_name=name,
            ok=ok,
            arguments_json=arguments,
            output_json=output_json,
            error_message=error,
            duration_ms=duration_ms,
        )
        log_event(
            "tool.executed",
            user_id=str(user_id),
            run_id=str(run_id) if run_id else None,
            tool_name=name,
            ok=ok,
            duration_ms=duration_ms,
            error=error,
        )
        return ToolCallResult(
            tool_name=name,
            ok=ok,
            output=output,
            error=error,
            duration_ms=duration_ms,
        )