from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class IngestDocumentRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    source_uri: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    chunk_size: int = Field(default=800, ge=100, le=4000)
    chunk_overlap: int = Field(default=120, ge=0, le=1000)


class DocumentResponse(BaseModel):
    id: UUID
    title: str
    source_uri: str | None
    status: str
    chunk_count: int
    created_at: datetime


class RagQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    mode: Literal["hybrid", "vector", "keyword"] = "hybrid"
    vector_weight: float = Field(default=0.7, ge=0.0, le=1.0)
    document_ids: list[UUID] | None = None
    run_id: UUID | None = None


class Citation(BaseModel):
    citation_index: int
    document_id: UUID
    chunk_id: UUID
    title: str
    source_uri: str | None
    chunk_index: int
    score: float
    excerpt: str


class RagQueryResponse(BaseModel):
    query: str
    mode: str
    citations: list[Citation]
    context_text: str