from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.models.repository import ModelRepository
from nexus.modules.models.schemas import ProviderType
from nexus.modules.models.service import ModelExecutionService
from nexus.shared.config import get_settings
from nexus.shared.db.session import get_db_session
from nexus.shared.security.fernet import FernetCipher


def get_model_cipher() -> FernetCipher:
    """Build a FernetCipher configured with provider fallback keys from settings."""
    settings = get_settings()
    fallback_keys = {
        ProviderType.OPENROUTER.value: getattr(settings, "openrouter_api_key", "") or "",
        ProviderType.OPENAI.value: getattr(settings, "openai_api_key", "") or "",
    }
    return FernetCipher.from_settings(fallback_plaintext_keys=fallback_keys)


def get_model_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ModelRepository:
    """Return a request-scoped ModelRepository bound to the transactional DB session."""
    return ModelRepository(session)


def get_model_execution_service(
    repo: Annotated[ModelRepository, Depends(get_model_repository)],
    cipher: Annotated[FernetCipher, Depends(get_model_cipher)],
) -> ModelExecutionService:
    """Return a request-scoped ModelExecutionService."""
    return ModelExecutionService(repo=repo, cipher=cipher)