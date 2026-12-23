from __future__ import annotations

import asyncio
import json
import uuid
from collections import deque
from typing import Any, Protocol


class TrainingQueue(Protocol):
    async def enqueue(self, job_id: uuid.UUID) -> None: ...
    async def dequeue(self, timeout_seconds: float = 1.0) -> uuid.UUID | None: ...


class InMemoryTrainingQueue:
    """Thread/async-safe FIFO queue fallback for tests and single-node local runs."""

    def __init__(self) -> None:
        self._items: deque[str] = deque()
        self._condition = asyncio.Condition()

    async def enqueue(self, job_id: uuid.UUID) -> None:
        async with self._condition:
            self._items.append(str(job_id))
            self._condition.notify()

    async def dequeue(self, timeout_seconds: float = 1.0) -> uuid.UUID | None:
        async with self._condition:
            if not self._items:
                try:
                    await asyncio.wait_for(self._condition.wait(), timeout=timeout_seconds)
                except TimeoutError:
                    return None
            if not self._items:
                return None
            raw = self._items.popleft()
            return uuid.UUID(raw)


class RedisTrainingQueue:
    """Redis list-backed queue using BLPOP."""

    def __init__(self, redis_client: Any, *, key: str = "nexus:training:jobs") -> None:
        self.redis = redis_client
        self.key = key

    async def enqueue(self, job_id: uuid.UUID) -> None:
        payload = json.dumps({"job_id": str(job_id)})
        await self.redis.rpush(self.key, payload)

    async def dequeue(self, timeout_seconds: float = 1.0) -> uuid.UUID | None:
        item = await self.redis.blpop(self.key, timeout=max(int(timeout_seconds), 1))
        if not item:
            return None
        _, raw = item
        data = json.loads(raw)
        return uuid.UUID(str(data["job_id"]))