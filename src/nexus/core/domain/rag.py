from uuid import UUID

from pydantic import BaseModel, Field


class DocumentIngestRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    source_uri: str | None = None
    content_type: str = Field(default="text/plain", max_length=64)
    chunk_size: int = Field(default=600, ge=100, le=8000)
    chunk_overlap: int = Field(default=100, ge=0, le=2000)
    metadata: dict[str, object] = Field(default_factory=dict)


class DocumentIngestResponse(BaseModel):
    document_id: UUID
    title: str
    chunks_created: int


class SearchQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=25)
    vector_weight: float = Field(default=0.7, ge=0.0, le=1.0)
    document_ids: list[UUID] | None = None


class SearchResultItem(BaseModel):
    chunk_id: UUID
    document_id: UUID
    document_title: str
    chunk_index: int
    content: str
    score: float


class Citation(BaseModel):
    citation_index: int
    document_id: UUID
    chunk_id: UUID
    document_title: str
    snippet: str


class RAGQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=25)
    vector_weight: float = Field(default=0.7, ge=0.0, le=1.0)
    model_id: UUID | None = None
    document_ids: list[UUID] | None = None


class RAGQueryResponse(BaseModel):
    answer: str
    citations: list[Citation]
    retrieved_chunks: list[SearchResultItem]
