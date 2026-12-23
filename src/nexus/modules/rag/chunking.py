from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class TextChunk:
    chunk_index: int
    content: str
    start_char: int
    end_char: int
    token_count: int


def chunk_text(
    text: str,
    *,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
) -> list[TextChunk]:
    """Split text into overlapping chunks while preserving character offsets."""
    cleaned = text.strip()
    if not cleaned:
        return []

    overlap = min(chunk_overlap, chunk_size - 1) if chunk_size > 1 else 0
    step = max(chunk_size - overlap, 1)
    chunks: list[TextChunk] = []

    start = 0
    idx = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            # Prefer breaking on a newline or whitespace boundary when close to end.
            boundary = max(text.rfind("\n\n", start, end), text.rfind(". ", start, end))
            if boundary > start + (chunk_size // 2):
                end = boundary + (2 if text[boundary : boundary + 2] == "\n\n" else 1)

        slice_text = text[start:end].strip()
        if slice_text:
            chunks.append(
                TextChunk(
                    chunk_index=idx,
                    content=slice_text,
                    start_char=start,
                    end_char=end,
                    token_count=max(len(slice_text) // 4, 1),
                )
            )
            idx += 1

        if end >= length:
            break
        start = max(end - overlap, start + 1)

    return chunks