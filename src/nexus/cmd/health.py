from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from nexus.modules.models.health import check_provider_health
from nexus.modules.models.models import LLMProvider
from nexus.shared.db.session import dispose_engine, get_engine
from nexus.shared.security.crypto import decrypt_secret


async def run_health_checks(*, provider_id: UUID | None, include_inactive: bool) -> int:
    """Run provider health checks and persist status/timestamp updates."""
    engine = get_engine()
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    failures = 0

    try:
        async with session_factory() as session:
            stmt = select(LLMProvider).order_by(LLMProvider.name.asc())
            if provider_id is not None:
                stmt = stmt.where(LLMProvider.id == provider_id)
            elif not include_inactive:
                stmt = stmt.where(LLMProvider.is_active.is_(True))

            providers = (await session.execute(stmt)).scalars().all()
            if not providers:
                print("No matching LLM providers found.")
                return 0

            for provider in providers:
                api_key = (
                    decrypt_secret(provider.encrypted_api_key)
                    if provider.encrypted_api_key
                    else None
                )
                healthy = await check_provider_health(provider, api_key)
                status_label = "HEALTHY" if healthy else "UNHEALTHY"
                print(
                    f"[{status_label}] {provider.name} ({provider.id}) base_url={provider.base_url}"
                )
                if not healthy:
                    failures += 1

            await session.commit()
    finally:
        await dispose_engine()

    return 1 if failures else 0
