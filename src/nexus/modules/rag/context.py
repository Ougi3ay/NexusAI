from __future__ import annotations

from contextvars import ContextVar
from uuid import UUID

from nexus.modules.rag.service import RagService

current_rag_service: ContextVar[RagService | None] = ContextVar(
    "current_rag_service",
    default=None,
)
current_rag_user_id: ContextVar[UUID | None] = ContextVar(
    "current_rag_user_id",
    default=None,
)
current_rag_run_id: ContextVar[UUID | None] = ContextVar(
    "current_rag_run_id",
    default=None,
)