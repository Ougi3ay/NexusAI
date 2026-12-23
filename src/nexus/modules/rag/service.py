from __future__ import annotations

import hashlib
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Protocol

from nexus.modules.observability.service import ObservabilityService, SpanRecorder, log_event
from nexus.modules.rag.chunking import chunk_text
from nexus.modules.rag.models import Document
from nexus.modules.rag.repository import RagRepository
from nexus.modules.rag.schemas import (
    Citation,
    DocumentResponse,
    IngestDocumentRequest,
    RagQueryRequest,
    RagQueryResponse,
)


class EmbeddingProvider(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class RagService:
    """Application service for document ingestion, hybrid search, and citations."""

    def __init__(
        self,
        repo: RagRepository,
        embedder: EmbeddingProvider | None = None,
        observability: ObservabilityService | None = None,
    ) -> None:
        self.repo = repo
        self.embedder = embedder
        self.observability = observability

    @asynccontextmanager
    async def _retrieval_span(
        self,
        *,
        run_id: uuid.UUID | None,
        mode: str,
        top_k: int,
    ) -> AsyncGenerator[SpanRecorder | None]:
        if self.observability is None or run_id is None:
            yield None
            return
        async with self.observability.span(
            run_id=run_id,
            kind="retrieval",
            name=f"rag.{mode}",
            attributes={"mode": mode, "top_k": top_k},
        ) as recorder:
            yield recorder

    async def ingest_document(
        self,
        *,
        user_id: uuid.UUID,
        req: IngestDocumentRequest,
    ) -> DocumentResponse:
        content_hash = hashlib.sha256(req.content.encode("utf-8")).hexdigest()
        existing = await self.repo.get_document_by_hash(user_id, content_hash)
        if existing is not None:
            docs = dict(await self.repo.list_documents(user_id))
            return DocumentResponse(
                id=existing.id,
                title=existing.title,
                source_uri=existing.source_uri,
                status=existing.status,
                chunk_count=docs.get(existing.id, 0),
                created_at=existing.created_at,
            )

        chunks = chunk_text(
            req.content,
            chunk_size=req.chunk_size,
            chunk_overlap=req.chunk_overlap,
        )
        embeddings: list[list[float] | None] = [None] * len(chunks)
        if chunks and self.embedder is not None:
            vectors = await self.embedder.embed([c.content for c in chunks])
            embeddings = list(vectors)

        doc = await self.repo.create_document(
            user_id=user_id,
            title=req.title,
            source_uri=req.source_uri,
            content_hash=content_hash,
            metadata_json=dict(req.metadata),
        )
        payloads = [
            {
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "token_count": chunk.token_count,
                "start_char": chunk.start_char,
                "end_char": chunk.end_char,
                "embedding": embeddings[idx],
                "metadata_json": {"title": req.title},
            }
            for idx, chunk in enumerate(chunks)
        ]
        await self.repo.create_chunks(document_id=doc.id, user_id=user_id, chunks=payloads)
        log_event(
            "rag.document.ingested",
            user_id=str(user_id),
            document_id=str(doc.id),
            chunks=len(payloads),
        )
        return DocumentResponse(
            id=doc.id,
            title=doc.title,
            source_uri=doc.source_uri,
            status=doc.status,
            chunk_count=len(payloads),
            created_at=doc.created_at,
        )

    async def query(
        self,
        *,
        user_id: uuid.UUID,
        req: RagQueryRequest,
    ) -> RagQueryResponse:
        candidate_limit = max(req.top_k * 3, 12)
        fused: dict[uuid.UUID, tuple[float, str, Document]] = {}

        async with self._retrieval_span(run_id=req.run_id, mode=req.mode, top_k=req.top_k):
            if req.mode in ("vector", "hybrid") and self.embedder is not None:
                query_vec = (await self.embedder.embed([req.query]))[0]
                vec_hits = await self.repo.vector_search(
                    user_id=user_id,
                    query_embedding=query_vec,
                    limit=candidate_limit,
                    document_ids=req.document_ids,
                )
                for rank_idx, (chunk, doc, _) in enumerate(vec_hits, start=1):
                    rrf = req.vector_weight / (60.0 + rank_idx)
                    prev_score, _, _ = fused.get(chunk.id, (0.0, chunk.content, doc))
                    fused[chunk.id] = (prev_score + rrf, chunk.content, doc)

            if req.mode in ("keyword", "hybrid"):
                kw_weight = 1.0 - req.vector_weight if req.mode == "hybrid" else 1.0
                kw_hits = await self.repo.keyword_search(
                    user_id=user_id,
                    query=req.query,
                    limit=candidate_limit,
                    document_ids=req.document_ids,
                )
                for rank_idx, (chunk, doc, _) in enumerate(kw_hits, start=1):
                    rrf = kw_weight / (60.0 + rank_idx)
                    prev_score, _, _ = fused.get(chunk.id, (0.0, chunk.content, doc))
                    fused[chunk.id] = (prev_score + rrf, chunk.content, doc)

        ranked = sorted(fused.items(), key=lambda kv: kv[1][0], reverse=True)[: req.top_k]

        citations: list[Citation] = []
        context_blocks: list[str] = []
        for idx, (chunk_id, (score, content, doc)) in enumerate(ranked, start=1):
            excerpt = content[:300] + ("..." if len(content) > 300 else "")
            citations.append(
                Citation(
                    citation_index=idx,
                    document_id=doc.id,
                    chunk_id=chunk_id,
                    title=doc.title,
                    source_uri=doc.source_uri,
                    chunk_index=idx - 1,
                    score=round(score, 6),
                    excerpt=excerpt,
                )
            )
            context_blocks.append(f"[{idx}] ({doc.title})\n{content}")

        return RagQueryResponse(
            query=req.query,
            mode=req.mode,
            citations=citations,
            context_text="\n\n---\n\n".join(context_blocks),
        )

    async def list_documents(self, user_id: uuid.UUID) -> list[DocumentResponse]:
        rows = await self.repo.list_documents(user_id)
        return [
            DocumentResponse(
                id=doc.id,
                title=doc.title,
                source_uri=doc.source_uri,
                status=doc.status,
                chunk_count=chunk_count,
                created_at=doc.created_at,
            )
            for doc, chunk_count in rows
        ]

    async def delete_document(self, user_id: uuid.UUID, document_id: uuid.UUID) -> bool:
        return await self.repo.delete_document(user_id, document_id)