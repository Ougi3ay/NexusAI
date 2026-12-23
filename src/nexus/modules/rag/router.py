from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from nexus.modules.auth.deps import get_current_user
from nexus.modules.auth.models import User
from nexus.modules.rag.deps import get_rag_service
from nexus.modules.rag.schemas import (
    DocumentResponse,
    IngestDocumentRequest,
    RagQueryRequest,
    RagQueryResponse,
)
from nexus.modules.rag.service import RagService

router = APIRouter(prefix="/api/v1/rag", tags=["rag"])


@router.post("/documents", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def ingest_document(
    body: IngestDocumentRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RagService, Depends(get_rag_service)],
) -> DocumentResponse:
    return await service.ingest_document(user_id=current_user.id, req=body)


@router.get("/documents", response_model=list[DocumentResponse])
async def list_documents(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RagService, Depends(get_rag_service)],
) -> list[DocumentResponse]:
    return await service.list_documents(current_user.id)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RagService, Depends(get_rag_service)],
) -> None:
    deleted = await service.delete_document(user_id=current_user.id, document_id=document_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")


@router.post("/query", response_model=RagQueryResponse)
async def query_rag(
    body: RagQueryRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[RagService, Depends(get_rag_service)],
) -> RagQueryResponse:
    return await service.query(user_id=current_user.id, req=body)