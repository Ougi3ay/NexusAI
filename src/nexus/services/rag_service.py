from uuid import UUID

from sqlalchemy import Float, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.core.domain.llm import ChatTurn, CompletionRequest
from nexus.core.domain.rag import (
    Citation,
    DocumentIngestRequest,
    DocumentIngestResponse,
    RAGQueryRequest,
    RAGQueryResponse,
    SearchQueryRequest,
    SearchResultItem,
)
from nexus.infrastructure.db.models import Document, DocumentChunk
from nexus.infrastructure.rag.chunker import chunk_text
from nexus.infrastructure.rag.embeddings import (
    DeterministicHashEmbeddingProvider,
    EmbeddingProvider,
)
from nexus.services.model_router import ModelRouter


class RAGService:
    """Handles document ingestion, hybrid pgvector + keyword search, and grounded answers."""

    def __init__(
        self,
        session: AsyncSession,
        embedding_provider: EmbeddingProvider | None = None,
    ) -> None:
        self._session = session
        self._embedder: EmbeddingProvider = (
            embedding_provider or DeterministicHashEmbeddingProvider()
        )
        self._router = ModelRouter(session)

    async def ingest_document(
        self, *, user_id: UUID, payload: DocumentIngestRequest
    ) -> DocumentIngestResponse:
        doc = Document(
            user_id=user_id,
            title=payload.title,
            source_uri=payload.source_uri,
            content_type=payload.content_type,
            extra_metadata=payload.metadata,
        )
        self._session.add(doc)
        await self._session.flush()
        await self._session.refresh(doc)

        text_chunks = chunk_text(
            payload.content,
            chunk_size=payload.chunk_size,
            chunk_overlap=payload.chunk_overlap,
        )
        vectors = await self._embedder.embed_texts([c.content for c in text_chunks])

        for item, vec in zip(text_chunks, vectors, strict=True):
            self._session.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=item.chunk_index,
                    content=item.content,
                    token_count=item.token_count,
                    embedding=vec,
                    extra_metadata={"source_uri": payload.source_uri},
                )
            )

        await self._session.flush()
        return DocumentIngestResponse(
            document_id=doc.id,
            title=doc.title,
            chunks_created=len(text_chunks),
        )

    async def search(
        self, *, user_id: UUID, request: SearchQueryRequest
    ) -> list[SearchResultItem]:
        query_vec = (await self._embedder.embed_texts([request.query]))[0]
        ts_vector = func.to_tsvector("english", DocumentChunk.content)
        ts_query = func.plainto_tsquery("english", request.query)
        fts_score = cast(func.coalesce(func.ts_rank_cd(ts_vector, ts_query), 0.0), Float)
        vector_sim = cast(1.0 - DocumentChunk.embedding.cosine_distance(query_vec), Float)

        keyword_weight = 1.0 - request.vector_weight
        hybrid_score = (
            cast(request.vector_weight, Float) 
            * vector_sim 
            + cast(keyword_weight, Float) 
            * fts_score
        ).label("hybrid_score")

        stmt = (
            select(
                DocumentChunk.id,
                DocumentChunk.document_id,
                Document.title,
                DocumentChunk.chunk_index,
                DocumentChunk.content,
                hybrid_score,
            )
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(
                Document.user_id == user_id,
                DocumentChunk.embedding.is_not(None),
            )
        )
        if request.document_ids:
            stmt = stmt.where(Document.id.in_(request.document_ids))

        stmt = stmt.order_by(hybrid_score.desc()).limit(request.top_k)
        rows = (await self._session.execute(stmt)).all()

        return [
            SearchResultItem(
                chunk_id=row.id,
                document_id=row.document_id,
                document_title=row.title,
                chunk_index=row.chunk_index,
                content=row.content,
                score=float(row.hybrid_score or 0.0),
            )
            for row in rows
        ]

    async def query_with_citations(
        self, *, user_id: UUID, request: RAGQueryRequest
    ) -> RAGQueryResponse:
        hits = await self.search(
            user_id=user_id,
            request=SearchQueryRequest(
                query=request.query,
                top_k=request.top_k,
                vector_weight=request.vector_weight,
                document_ids=request.document_ids,
            ),
        )

        citations: list[Citation] = []
        context_blocks: list[str] = []
        for idx, hit in enumerate(hits, start=1):
            citations.append(
                Citation(
                    citation_index=idx,
                    document_id=hit.document_id,
                    chunk_id=hit.chunk_id,
                    document_title=hit.document_title,
                    snippet=hit.content[:240],
                )
            )
            context_blocks.append(f"[{idx}] ({hit.document_title}) {hit.content}")

        grounded_context = "\n\n".join(context_blocks) if context_blocks else "No matching context."
        completion = await self._router.complete(
            user_id=user_id,
            request=CompletionRequest(
                model_id=request.model_id,
                messages=[
                    ChatTurn(
                        role="system",
                        content=(
                            "Answer strictly using the provided context chunks and cite sources "
                            "inline as [1], [2], etc. If context is insufficient, state that "
                            "clearly."
                        ),
                    ),
                    ChatTurn(
                        role="user",
                        content=f"Context:\n{grounded_context}\n\nQuestion: {request.query}",
                    ),
                ],
            ),
        )

        return RAGQueryResponse(
            answer=completion.content,
            citations=citations,
            retrieved_chunks=hits,
        )