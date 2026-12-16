from typing import Annotated

from fastapi import APIRouter, Depends

from nexus.api.v1.auth import get_current_user
from nexus.core.domain.observability import EvalRunRequest, EvalRunResponse
from nexus.infrastructure.db.models import User
from nexus.services.eval_service import EvalService

router = APIRouter(prefix="/evals", tags=["evals"])


@router.post("/run", response_model=EvalRunResponse)
async def run_evaluation_suite(
    payload: EvalRunRequest,
    _current_user: Annotated[User, Depends(get_current_user)],
) -> EvalRunResponse:
    service = EvalService()
    return service.run_suite(payload)
