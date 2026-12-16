import math

import pytest

from nexus.infrastructure.rag.chunker import chunk_text
from nexus.infrastructure.rag.embeddings import DeterministicHashEmbeddingProvider


def test_chunk_text_creates_overlapping_chunks() -> None:
    text = (
        "Nexus AI uses a modular monolith architecture with PostgreSQL and pgvector. "
        "Hybrid retrieval combines semantic vector similarity with lexical full-text search. "
        "Each chunk preserves its sequence index and approximate token estimate for context "
        "budgets."
    )

    chunks = chunk_text(text, chunk_size=110, chunk_overlap=25)
    assert len(chunks) >= 3
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(c.content and c.token_count >= 1 for c in chunks)


def test_chunk_text_empty_returns_empty_list() -> None:
    assert chunk_text("   \n\t  ") == []


@pytest.mark.asyncio
async def test_deterministic_embeddings_are_unit_normalized() -> None:
    provider = DeterministicHashEmbeddingProvider(dimensions=1536)
    vectors = await provider.embed_texts(["pgvector hybrid search", "langgraph checkpointing"])

    assert len(vectors) == 2
    for vec in vectors:
        assert len(vec) == 1536
        norm = math.sqrt(sum(v * v for v in vec))
        assert math.isclose(norm, 1.0, rel_tol=1e-5)
