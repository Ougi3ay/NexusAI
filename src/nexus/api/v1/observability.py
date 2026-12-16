from fastapi import APIRouter, Response
from pydantic import BaseModel

from nexus.infrastructure.observability.metrics import metrics_registry

router = APIRouter(tags=["observability"])


class ReadinessResponse(BaseModel):
    status: str
    service: str


@router.get("/ready", response_model=ReadinessResponse)
async def readiness_check() -> ReadinessResponse:
    return ReadinessResponse(status="ready", service="nexus-ai")


@router.get("/metrics")
async def prometheus_metrics() -> Response:
    return Response(
        content=metrics_registry.render_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
