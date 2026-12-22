from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.observability.metrics import metrics_registry
from nexus.modules.observability.schemas import EvalRunRequest, EvalRunResponse
from nexus.modules.observability.service import EvalService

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


@router.post("/evals/run", response_model=EvalRunResponse, tags=["evals"])
async def run_evaluation_suite(
    payload: EvalRunRequest,
    _current_user: Annotated[User, Depends(get_current_user)],
) -> EvalRunResponse:
    service = EvalService()
    return service.run_suite(payload)
