from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.rag.models import Document, DocumentChunk


class RagRepository:
    """Data-access layer for documents, chunks, pgvector search, and FTS."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_document_by_hash(
        self,
        user_id: uuid.UUID,
        content_hash: str,
    ) -> Document | None:
        stmt = select(Document).where(
            Document.user_id == user_id,
            Document.content_hash == content_hash,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_document(
        self,
        *,
        user_id: uuid.UUID,
        title: str,
        source_uri: str | None,
        content_hash: str,
        metadata_json: dict[str, Any],
    ) -> Document:
        doc = Document(
            user_id=user_id,
            title=title,
            source_uri=source_uri,
            content_hash=content_hash,
            metadata_json=metadata_json,
            status="indexed",
        )
        self.session.add(doc)
        await self.session.flush()
        return doc

    async def create_chunks(
        self,
        *,
        document_id: uuid.UUID,
        user_id: uuid.UUID,
        chunks: list[dict[str, Any]],
    ) -> list[DocumentChunk]:
        rows = [
            DocumentChunk(
                document_id=document_id,
                user_id=user_id,
                chunk_index=item["chunk_index"],
                content=item["content"],
                token_count=item["token_count"],
                start_char=item["start_char"],
                end_char=item["end_char"],
                embedding=item.get("embedding"),
                metadata_json=item.get("metadata_json") or {},
            )
            for item in chunks
        ]
        self.session.add_all(rows)
        await self.session.flush()
        return rows

    async def list_documents(self, user_id: uuid.UUID) -> list[tuple[Document, int]]:
        count_subq = (
            select(
                DocumentChunk.document_id,
                func.count(DocumentChunk.id).label("chunk_count"),
            )
            .group_by(DocumentChunk.document_id)
            .subquery()
        )
        stmt = (
            select(Document, func.coalesce(count_subq.c.chunk_count, 0))
            .outerjoin(count_subq, Document.id == count_subq.c.document_id)
            .where(Document.user_id == user_id)
            .order_by(desc(Document.created_at))
        )
        result = await self.session.execute(stmt)
        return [(row[0], int(row[1])) for row in result.all()]

    async def delete_document(self, user_id: uuid.UUID, document_id: uuid.UUID) -> bool:
        doc = await self.session.get(Document, document_id)
        if doc is None or doc.user_id != user_id:
            return False
        await self.session.delete(doc)
        await self.session.flush()
        return True

    async def vector_search(
        self,
        *,
        user_id: uuid.UUID,
        query_embedding: list[float],
        limit: int,
        document_ids: list[uuid.UUID] | None = None,
    ) -> list[tuple[DocumentChunk, Document, float]]:
        distance = DocumentChunk.embedding.cosine_distance(query_embedding)
        stmt = (
            select(DocumentChunk, Document, (1.0 - distance).label("score"))
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(
                DocumentChunk.user_id == user_id,
                DocumentChunk.embedding.is_not(None),
            )
        )
        if document_ids:
            stmt = stmt.where(DocumentChunk.document_id.in_(document_ids))
        stmt = stmt.order_by(distance.asc()).limit(limit)
        result = await self.session.execute(stmt)
        return [(r[0], r[1], float(r[2])) for r in result.all()]

    async def keyword_search(
        self,
        *,
        user_id: uuid.UUID,
        query: str,
        limit: int,
        document_ids: list[uuid.UUID] | None = None,
    ) -> list[tuple[DocumentChunk, Document, float]]:
        ts_vector = func.to_tsvector("english", DocumentChunk.content)
        ts_query = func.plainto_tsquery("english", query)
        rank = func.ts_rank_cd(ts_vector, ts_query)
        stmt = (
            select(DocumentChunk, Document, rank.label("score"))
            .join(Document, DocumentChunk.document_id == Document.id)
            .where(
                DocumentChunk.user_id == user_id,
                ts_vector.op("@@")(ts_query),
            )
        )
        if document_ids:
            stmt = stmt.where(DocumentChunk.document_id.in_(document_ids))
        stmt = stmt.order_by(desc(rank)).limit(limit)
        result = await self.session.execute(stmt)
        return [(r[0], r[1], float(r[2])) for r in result.all()]