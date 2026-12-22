import argparse
import asyncio
import signal
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from nexus.modules.training.queue import RedisJobQueue
from nexus.modules.training.worker import process_single_training_job, worker_loop
from nexus.shared.config import get_settings
from nexus.shared.db.session import dispose_engine, get_engine


def _build_session_factory() -> async_sessionmaker[AsyncSession]:
    engine = get_engine()
    return async_sessionmaker(engine, expire_on_commit=False)


async def _run_worker(*, job_id: UUID | None) -> None:
    settings = get_settings()
    redis_url = str(getattr(settings, "redis_url", "redis://localhost:6379/0"))
    redis_client = Redis.from_url(redis_url)
    queue = RedisJobQueue(redis_client)
    session_factory = _build_session_factory()
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    try:
        if job_id is not None:
            async with session_factory() as session:
                await process_single_training_job(
                    session=session,
                    queue=queue,
                    job_id=job_id,
                )
                await session.commit()
        else:
            await worker_loop(
                session_factory=lambda: _create_session(session_factory),
                queue=queue,
                stop_event=stop_event,
            )
    finally:
        await redis_client.aclose()
        await dispose_engine()


async def _create_session(factory: async_sessionmaker[AsyncSession]) -> AsyncSession:
    return factory()


def main() -> None:
    parser = argparse.ArgumentParser(description="Nexus AI training worker CLI")
    parser.add_argument(
        "--job-id",
        type=UUID,
        default=None,
        help="Run a single training job ID and exit instead of polling Redis.",
    )
    args = parser.parse_args()
    asyncio.run(_run_worker(job_id=args.job_id))


if __name__ == "__main__":
    main()
