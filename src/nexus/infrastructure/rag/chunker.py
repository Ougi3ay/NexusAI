from dataclasses import dataclass


@dataclass
class TextChunk:
    chunk_index: int
    content: str
    token_count: int


def chunk_text(
    text: str,
    *,
    chunk_size: int = 600,
    chunk_overlap: int = 100,
) -> list[TextChunk]:
    """Split text into overlapping chunks preferring paragraph/sentence/whitespace boundaries."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return []

    effective_overlap = min(chunk_overlap, max(0, chunk_size - 1))
    max(1, chunk_size - effective_overlap)
    chunks: list[TextChunk] = []
    start = 0
    idx = 0

    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        if end < len(cleaned):
            split_at = cleaned.rfind(" ", start + (chunk_size // 2), end)
            if split_at > start:
                end = split_at

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(
                TextChunk(
                    chunk_index=idx,
                    content=piece,
                    token_count=max(1, len(piece) // 4),
                )
            )
            idx += 1

        if end >= len(cleaned):
            break
        start = max(start + 1, end - effective_overlap)

    return chunks
