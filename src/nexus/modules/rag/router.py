from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.rag.schemas import (
    DocumentIngestRequest,
    DocumentIngestResponse,
    RAGQueryRequest,
    RAGQueryResponse,
    SearchQueryRequest,
    SearchResultItem,
)
from nexus.modules.rag.service import RAGService
from nexus.shared.db.session import get_db_session

router = APIRouter(prefix="/rag", tags=["rag"])


@router.post("/ingest", response_model=DocumentIngestResponse)
async def ingest_document(
    payload: DocumentIngestRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DocumentIngestResponse:
    service = RAGService(session)
    return await service.ingest_document(user_id=current_user.id, payload=payload)


@router.post("/search", response_model=list[SearchResultItem])
async def hybrid_search(
    payload: SearchQueryRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[SearchResultItem]:
    service = RAGService(session)
    return await service.search(user_id=current_user.id, request=payload)


@router.post("/query", response_model=RAGQueryResponse)
async def rag_query(
    payload: RAGQueryRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RAGQueryResponse:
    service = RAGService(session)
    return await service.query_with_citations(user_id=current_user.id, request=payload)
