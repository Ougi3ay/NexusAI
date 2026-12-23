from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.agent.models import AgentRun


class AgentRepository:
    """Data-access layer for persisted LangGraph agent runs."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_run(
        self,
        *,
        user_id: uuid.UUID,
        thread_id: str,
        trace_run_id: uuid.UUID | None = None,
    ) -> AgentRun:
        run = AgentRun(
            user_id=user_id,
            thread_id=thread_id,
            trace_run_id=trace_run_id,
            status="running",
        )
        self.session.add(run)
        await self.session.flush()
        return run

    async def get_run_by_thread(self, user_id: uuid.UUID, thread_id: str) -> AgentRun | None:
        stmt = select(AgentRun).where(
            AgentRun.user_id == user_id,
            AgentRun.thread_id == thread_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_runs(self, user_id: uuid.UUID, *, limit: int = 50) -> list[AgentRun]:
        stmt = (
            select(AgentRun)
            .where(AgentRun.user_id == user_id)
            .order_by(desc(AgentRun.created_at))
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_run_state(
        self,
        run: AgentRun,
        *,
        status: str,
        interrupt_payload: dict[str, object] | None = None,
        final_output: str | None = None,
        error_message: str | None = None,
        ended_at: datetime | None = None,
    ) -> AgentRun:
        run.status = status
        run.interrupt_payload = interrupt_payload
        run.final_output = final_output
        run.error_message = error_message
        run.ended_at = ended_at
        await self.session.flush()
        return run