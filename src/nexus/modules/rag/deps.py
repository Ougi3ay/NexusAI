from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.observability.deps import get_observability_service
from nexus.modules.observability.service import ObservabilityService
from nexus.modules.rag.repository import RagRepository
from nexus.modules.rag.service import RagService
from nexus.shared.db.session import get_db_session


def get_rag_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RagRepository:
    return RagRepository(session)


def get_rag_service(
    repo: Annotated[RagRepository, Depends(get_rag_repository)],
    observability: Annotated[ObservabilityService, Depends(get_observability_service)],
) -> RagService:
    return RagService(repo=repo, embedder=None, observability=observability)