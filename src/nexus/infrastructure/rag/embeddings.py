import hashlib
import math
from typing import Protocol


class EmbeddingProvider(Protocol):
    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class DeterministicHashEmbeddingProvider:
    """Lightweight normalized embedding generator for local/test runs without external calls."""

    def __init__(self, dimensions: int = 1536) -> None:
        self._dimensions = dimensions

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self._dimensions
            tokens = text.lower().split() or [text.lower()]
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                for i in range(0, len(digest), 2):
                    slot = int.from_bytes(digest[i : i + 2], "big") % self._dimensions
                    sign = 1.0 if (digest[i] % 2 == 0) else -1.0
                    vec[slot] += sign

            norm = math.sqrt(sum(val * val for val in vec))
            if norm > 0.0:
                vec = [val / norm for val in vec]
            vectors.append(vec)
        return vectors
