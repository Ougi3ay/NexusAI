from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.observability.models import TraceRun, TraceSpan
from nexus.modules.observability.repository import ObservabilityRepository
from nexus.shared.middleware.trace import current_request_id, current_trace_id

logger = logging.getLogger("nexus.observability")


class RunNotFoundError(LookupError):
    """Raised when a TraceRun does not exist."""


@dataclass(slots=True)
class SpanRecorder:
    """Mutable handle passed into an active span context manager."""

    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: Decimal = Decimal("0")
    attributes: dict[str, Any] | None = None


def log_event(event: str, **fields: Any) -> None:
    """Emit a structured JSON log line enriched with active request/trace IDs."""
    payload = {
        "event": event,
        "trace_id": current_trace_id.get(),
        "request_id": current_request_id.get(),
        **fields,
    }
    logger.info(json.dumps(payload, default=str))


class ObservabilityService:
    """Application service for trace runs, spans, structured events, and metrics."""

    def __init__(self, repo: ObservabilityRepository) -> None:
        self.repo = repo

    @classmethod
    def from_session(cls, session: AsyncSession) -> ObservabilityService:
        return cls(repo=ObservabilityRepository(session))

    async def start_run(
        self,
        *,
        user_id: uuid.UUID | None,
        name: str,
        trace_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TraceRun:
        resolved_trace_id = trace_id or current_trace_id.get() or str(uuid.uuid4())
        run = await self.repo.create_run(
            trace_id=resolved_trace_id,
            user_id=user_id,
            name=name,
            metadata_json=dict(metadata or {}),
        )
        log_event("run.started", run_id=str(run.id), name=name, trace_id=resolved_trace_id)
        return run

    async def finish_run(
        self,
        run_id: uuid.UUID,
        *,
        status: str = "ok",
        started_monotonic: float | None = None,
        total_tokens: int = 0,
        cost_usd: Decimal = Decimal("0"),
        error_message: str | None = None,
    ) -> TraceRun:
        run = await self.repo.get_run(run_id)
        if run is None:
            raise RunNotFoundError(f"TraceRun {run_id} not found")

        duration_ms = (
            int((time.perf_counter() - started_monotonic) * 1000)
            if started_monotonic is not None
            else run.duration_ms
        )
        finished = await self.repo.finish_run(
            run,
            status=status,
            duration_ms=max(duration_ms, 0),
            total_tokens=total_tokens,
            cost_usd=cost_usd,
            ended_at=datetime.now(UTC),
            error_message=error_message,
        )
        log_event(
            "run.finished",
            run_id=str(run.id),
            status=status,
            duration_ms=finished.duration_ms,
            total_tokens=total_tokens,
            cost_usd=str(cost_usd),
        )
        return finished

    @asynccontextmanager
    async def span(
        self,
        *,
        run_id: uuid.UUID,
        kind: str,
        name: str,
        parent_span_id: uuid.UUID | None = None,
        attributes: dict[str, Any] | None = None,
    ) -> AsyncIterator[SpanRecorder]:
        recorder = SpanRecorder(attributes=dict(attributes or {}))
        started = time.perf_counter()
        status = "ok"
        error_message: str | None = None
        try:
            yield recorder
        except Exception as exc:
            status = "error"
            error_message = str(exc)
            raise
        finally:
            duration_ms = max(int((time.perf_counter() - started) * 1000), 0)
            span_row: TraceSpan = await self.repo.create_span(
                run_id=run_id,
                parent_span_id=parent_span_id,
                kind=kind,
                name=name,
                status=status,
                duration_ms=duration_ms,
                input_tokens=recorder.input_tokens,
                output_tokens=recorder.output_tokens,
                cost_usd=recorder.cost_usd,
                attributes=recorder.attributes or {},
                error_message=error_message,
            )
            log_event(
                "span.recorded",
                span_id=str(span_row.id),
                run_id=str(run_id),
                kind=kind,
                name=name,
                status=status,
                duration_ms=duration_ms,
            )

    async def list_runs(self, user_id: uuid.UUID, *, limit: int = 50) -> list[TraceRun]:
        return await self.repo.list_runs(user_id, limit=limit)

    async def get_metrics_summary(self, user_id: uuid.UUID) -> dict[str, Any]:
        total_runs, error_runs, avg_ms, total_tokens, total_cost = (
            await self.repo.summarize_metrics(user_id)
        )
        error_rate = (error_runs / total_runs) if total_runs else 0.0
        return {
            "runs_total": total_runs,
            "error_runs": error_runs,
            "error_rate": round(error_rate, 4),
            "avg_duration_ms": round(avg_ms, 2),
            "total_tokens": total_tokens,
            "total_cost_usd": total_cost,
        }