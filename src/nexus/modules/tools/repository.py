from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.tools.models import ToolDefinition, ToolExecutionLog


class ToolRepository:
    """Data-access layer for tool definitions and execution logs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_definitions(self, *, active_only: bool = True) -> list[ToolDefinition]:
        stmt = select(ToolDefinition).order_by(ToolDefinition.name.asc())
        if active_only:
            stmt = stmt.where(ToolDefinition.is_active.is_(True))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def log_execution(
        self,
        *,
        user_id: uuid.UUID,
        tool_name: str,
        ok: bool,
        arguments_json: dict[str, Any],
        output_json: dict[str, Any] | None,
        error_message: str | None,
        duration_ms: int,
    ) -> ToolExecutionLog:
        record = ToolExecutionLog(
            user_id=user_id,
            tool_name=tool_name,
            ok=ok,
            arguments_json=arguments_json,
            output_json=output_json,
            error_message=error_message,
            duration_ms=duration_ms,
        )
        self.session.add(record)
        await self.session.flush()
        return record