from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.models import User
from nexus.modules.auth.repository import AuthRepository
from nexus.modules.auth.service import AuthService
from nexus.modules.auth.tokens import InvalidTokenError, decode_access_token
from nexus.shared.db.session import get_db_session

bearer_scheme = HTTPBearer(auto_error=False)


def get_auth_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthRepository:
    """Return a request-scoped AuthRepository."""
    return AuthRepository(session)


def get_auth_service(
    repo: Annotated[AuthRepository, Depends(get_auth_repository)],
) -> AuthService:
    """Return a request-scoped AuthService."""
    return AuthService(repo=repo)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    repo: Annotated[AuthRepository, Depends(get_auth_repository)],
) -> User:
    """Validate the Bearer JWT and return the active User row."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = decode_access_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = await repo.get_user_by_id(claims.sub)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return user


def require_role(*allowed_roles: str) -> Callable[..., Coroutine[Any, Any, User]]:
    """Dependency factory enforcing one of the allowed user roles."""

    async def _guard(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return _guard