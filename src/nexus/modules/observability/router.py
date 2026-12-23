from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.observability.deps import get_observability_service
from nexus.modules.observability.schemas import (
    MetricsSummaryResponse,
    RecordSpanRequest,
    RunSummaryResponse,
    SpanResponse,
    StartRunRequest,
)
from nexus.modules.observability.service import ObservabilityService, RunNotFoundError

router = APIRouter(prefix="/api/v1/observability", tags=["observability"])


@router.post("/runs", response_model=RunSummaryResponse, status_code=status.HTTP_201_CREATED)
async def start_run(
    body: StartRunRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ObservabilityService, Depends(get_observability_service)],
) -> RunSummaryResponse:
    run = await service.start_run(
        user_id=current_user.id,
        name=body.name,
        trace_id=body.trace_id,
        metadata=body.metadata,
    )
    return RunSummaryResponse(
        id=run.id,
        trace_id=run.trace_id,
        name=run.name,
        status=run.status,
        duration_ms=run.duration_ms,
        total_tokens=run.total_tokens,
        cost_usd=run.cost_usd,
        error_message=run.error_message,
        created_at=run.created_at,
        ended_at=run.ended_at,
    )


@router.post("/spans", response_model=SpanResponse, status_code=status.HTTP_201_CREATED)
async def record_span(
    body: RecordSpanRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ObservabilityService, Depends(get_observability_service)],
) -> SpanResponse:
    _ = current_user
    run = await service.repo.get_run(body.run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    try:
        async with service.span(
            run_id=body.run_id,
            parent_span_id=body.parent_span_id,
            kind=body.kind,
            name=body.name,
            attributes=body.attributes,
        ) as rec:
            rec.input_tokens = body.input_tokens
            rec.output_tokens = body.output_tokens
            rec.cost_usd = body.cost_usd
            if body.status == "error":
                raise RuntimeError(body.error_message or "Span reported error")
    except RuntimeError:
        pass

    # Fetch latest span via flush-backed repo if needed; simplified response below:
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Use ObservabilityService.span() internally or return persisted span row",
    )


@router.get("/runs", response_model=list[RunSummaryResponse])
async def list_runs(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ObservabilityService, Depends(get_observability_service)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[RunSummaryResponse]:
    runs = await service.list_runs(current_user.id, limit=limit)
    return [
        RunSummaryResponse(
            id=r.id,
            trace_id=r.trace_id,
            name=r.name,
            status=r.status,
            duration_ms=r.duration_ms,
            total_tokens=r.total_tokens,
            cost_usd=r.cost_usd,
            error_message=r.error_message,
            created_at=r.created_at,
            ended_at=r.ended_at,
        )
        for r in runs
    ]


@router.get("/metrics", response_model=MetricsSummaryResponse)
async def get_metrics(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[ObservabilityService, Depends(get_observability_service)],
) -> MetricsSummaryResponse:
    summary = await service.get_metrics_summary(current_user.id)
    return MetricsSummaryResponse(**summary)