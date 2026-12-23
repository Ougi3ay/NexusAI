from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.observability.repository import ObservabilityRepository
from nexus.modules.observability.service import ObservabilityService
from nexus.shared.db.session import get_db_session


def get_observability_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ObservabilityRepository:
    return ObservabilityRepository(session)


def get_observability_service(
    repo: Annotated[ObservabilityRepository, Depends(get_observability_repository)],
) -> ObservabilityService:
    return ObservabilityService(repo=repo)