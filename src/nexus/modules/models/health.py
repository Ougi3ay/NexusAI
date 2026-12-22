from datetime import UTC, datetime

import httpx

from nexus.modules.models.models import LLMProvider
from nexus.modules.models.schemas import ProviderType


async def check_provider_health(provider: LLMProvider, api_key: str | None) -> bool:
    """Verify provider endpoint reachability/authentication without spending large token budgets."""
    provider_type = ProviderType(provider.name)
    now = datetime.now(UTC)

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            match provider_type:
                case ProviderType.OLLAMA:
                    base = (provider.base_url or "http://localhost:11434").rstrip("/")
                    resp = await client.get(f"{base}/api/tags")
                    healthy = resp.status_code == 200
                case ProviderType.OPENAI:
                    base = (provider.base_url or "https://api.openai.com/v1").rstrip("/")
                    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
                    resp = await client.get(f"{base}/models", headers=headers)
                    healthy = resp.status_code == 200
                case ProviderType.OPENROUTER:
                    base = (provider.base_url or "https://openrouter.ai/api/v1").rstrip("/")
                    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
                    resp = await client.get(f"{base}/models", headers=headers)
                    healthy = resp.status_code == 200
                case ProviderType.ANTHROPIC:
                    headers = {
                        "x-api-key": api_key or "",
                        "anthropic-version": "2023-06-01",
                    }
                    resp = await client.get("https://api.anthropic.com/v1/models", headers=headers)
                    healthy = resp.status_code in (200, 404)
                case ProviderType.GEMINI:
                    params = {"key": api_key} if api_key else {}
                    resp = await client.get(
                        "https://generativelanguage.googleapis.com/v1beta/models",
                        params=params,
                    )
                    healthy = resp.status_code == 200
                case ProviderType.HUGGINGFACE:
                    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
                    resp = await client.get(
                        "https://huggingface.co/api/whoami-v2",
                        headers=headers,
                    )
                    healthy = resp.status_code == 200
                case _:
                    healthy = False
    except httpx.HTTPError:
        healthy = False

    provider.is_healthy = healthy
    provider.last_health_check = now
    return healthy
