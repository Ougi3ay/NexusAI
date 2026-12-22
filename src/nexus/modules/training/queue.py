from typing import Protocol
from uuid import UUID

from redis.asyncio import Redis

TRAINING_QUEUE_KEY = "nexus:training:queue"
CANCEL_KEY_PREFIX = "nexus:training:cancel:"


class JobQueue(Protocol):
    async def enqueue_job(self, job_id: UUID) -> None: ...
    async def dequeue_job(self, timeout_seconds: int = 2) -> UUID | None: ...
    async def request_cancel(self, job_id: UUID) -> None: ...
    async def is_cancel_requested(self, job_id: UUID) -> bool: ...


class RedisJobQueue:
    """Redis-backed FIFO queue and cancellation flag store for ML training jobs."""

    def __init__(self, redis_client: Redis) -> None:
        self._redis = redis_client

    async def enqueue_job(self, job_id: UUID) -> None:
        await self._redis.lpush(TRAINING_QUEUE_KEY, str(job_id))

    async def dequeue_job(self, timeout_seconds: int = 2) -> UUID | None:
        item = await self._redis.brpop([TRAINING_QUEUE_KEY], timeout=timeout_seconds)
        if item is None:
            return None
        _, raw_id = item
        decoded = raw_id.decode("utf-8") if isinstance(raw_id, bytes) else str(raw_id)
        return UUID(decoded)

    async def request_cancel(self, job_id: UUID) -> None:
        await self._redis.set(f"{CANCEL_KEY_PREFIX}{job_id}", "1", ex=86_400)

    async def is_cancel_requested(self, job_id: UUID) -> bool:
        val = await self._redis.get(f"{CANCEL_KEY_PREFIX}{job_id}")
        return val is not None
