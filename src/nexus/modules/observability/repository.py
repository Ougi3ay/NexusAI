from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.observability.models import TraceRun, TraceSpan


class ObservabilityRepository:
    """Data-access layer for trace runs, spans, and aggregate metrics."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_run(
        self,
        *,
        trace_id: str,
        user_id: uuid.UUID | None,
        name: str,
        metadata_json: dict[str, object],
    ) -> TraceRun:
        run = TraceRun(
            trace_id=trace_id,
            user_id=user_id,
            name=name,
            status="running",
            metadata_json=metadata_json,
        )
        self.session.add(run)
        await self.session.flush()
        return run

    async def get_run(self, run_id: uuid.UUID) -> TraceRun | None:
        return await self.session.get(TraceRun, run_id)

    async def finish_run(
        self,
        run: TraceRun,
        *,
        status: str,
        duration_ms: int,
        total_tokens: int,
        cost_usd: Decimal,
        ended_at: datetime,
        error_message: str | None = None,
    ) -> TraceRun:
        run.status = status
        run.duration_ms = duration_ms
        run.total_tokens = total_tokens
        run.cost_usd = cost_usd
        run.ended_at = ended_at
        run.error_message = error_message
        await self.session.flush()
        return run

    async def create_span(
        self,
        *,
        run_id: uuid.UUID,
        parent_span_id: uuid.UUID | None,
        kind: str,
        name: str,
        status: str,
        duration_ms: int,
        input_tokens: int,
        output_tokens: int,
        cost_usd: Decimal,
        attributes: dict[str, object],
        error_message: str | None,
    ) -> TraceSpan:
        span = TraceSpan(
            run_id=run_id,
            parent_span_id=parent_span_id,
            kind=kind,
            name=name,
            status=status,
            duration_ms=duration_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_usd,
            attributes=attributes,
            error_message=error_message,
        )
        self.session.add(span)
        await self.session.flush()
        return span

    async def list_runs(
        self,
        user_id: uuid.UUID,
        *,
        limit: int = 50,
    ) -> list[TraceRun]:
        stmt = (
            select(TraceRun)
            .where(TraceRun.user_id == user_id)
            .order_by(TraceRun.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def summarize_metrics(
        self,
        user_id: uuid.UUID,
    ) -> tuple[int, int, float, int, Decimal]:
        stmt = select(
            func.count(TraceRun.id),
            func.coalesce(func.avg(TraceRun.duration_ms), 0.0),
            func.coalesce(func.sum(TraceRun.total_tokens), 0),
            func.coalesce(func.sum(TraceRun.cost_usd), Decimal("0")),
        ).where(TraceRun.user_id == user_id)
        total_runs, avg_ms, total_tokens, total_cost = (await self.session.execute(stmt)).one()

        err_stmt = select(func.count(TraceRun.id)).where(
            TraceRun.user_id == user_id,
            TraceRun.status == "error",
        )
        error_runs = (await self.session.execute(err_stmt)).scalar_one()
        return int(total_runs), int(error_runs), float(avg_ms), int(total_tokens), Decimal(total_cost)