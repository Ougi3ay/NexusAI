from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.modules.auth.models import RefreshToken, User
from nexus.modules.auth.tokens import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from nexus.shared.config import get_settings
from nexus.shared.security.crypto import hash_password, verify_password


class AuthError(Exception):
    """Domain-level authentication error mapped to HTTP in the API layer."""

    def __init__(self, status_code: int, detail: str, *, www_authenticate: bool = False) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.www_authenticate = www_authenticate


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    expires_in: int
    raw_refresh_token: str


def set_refresh_cookie(response: Response, raw_token: str) -> None:
    settings = get_settings()
    max_age = settings.refresh_token_expire_days * 24 * 60 * 60
    expires_at = datetime.now(UTC) + timedelta(seconds=max_age)
    is_secure = settings.environment != "development"
    samesite = settings.refresh_cookie_samesite
    if samesite == "none" and not is_secure:
        samesite = "lax"

    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_token,
        max_age=max_age,
        expires=expires_at,
        path=settings.refresh_cookie_path,
        httponly=True,
        secure=is_secure,
        samesite=samesite,
    )


def clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
    )


async def _issue_refresh_token(session: AsyncSession, user_id: UUID) -> tuple[str, RefreshToken]:
    raw_token, token_hash, expires_at = generate_refresh_token()
    record = RefreshToken(
        user_id=user_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    session.add(record)
    await session.flush()
    return raw_token, record


async def register_user(session: AsyncSession, email: str, password: str) -> User:
    normalized_email = email.lower()
    existing = await session.execute(select(User).where(User.email == normalized_email))
    if existing.scalar_one_or_none() is not None:
        raise AuthError(status_code=409, detail="Email already registered")

    user = User(
        email=normalized_email,
        hashed_password=hash_password(password),
        role="user",
        is_active=True,
    )
    session.add(user)
    await session.flush()
    await session.refresh(user)
    return user


async def authenticate_user(session: AsyncSession, email: str, password: str) -> TokenPair:
    normalized_email = email.lower()
    result = await session.execute(select(User).where(User.email == normalized_email))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.hashed_password):
        raise AuthError(
            status_code=401,
            detail="Invalid email or password",
            www_authenticate=True,
        )

    if not user.is_active:
        raise AuthError(status_code=403, detail="User account is inactive")

    raw_refresh, _ = await _issue_refresh_token(session=session, user_id=user.id)
    access_token, expires_in = create_access_token(user_id=user.id, role=user.role)
    return TokenPair(
        access_token=access_token,
        expires_in=expires_in,
        raw_refresh_token=raw_refresh,
    )


async def rotate_refresh_token(session: AsyncSession, raw_token: str | None) -> TokenPair:
    if not raw_token:
        raise AuthError(status_code=401, detail="Missing refresh token")

    now = datetime.now(UTC)
    token_hash = hash_refresh_token(raw_token)
    result = await session.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    existing = result.scalar_one_or_none()

    if existing is None:
        raise AuthError(status_code=401, detail="Invalid refresh token")

    if existing.revoked_at is not None:
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == existing.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        raise AuthError(
            status_code=401,
            detail="Refresh token reuse detected; session revoked",
        )

    if existing.expires_at <= now:
        existing.revoked_at = now
        raise AuthError(status_code=401, detail="Refresh token expired")

    user_result = await session.execute(select(User).where(User.id == existing.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        existing.revoked_at = now
        raise AuthError(status_code=401, detail="User not found or inactive")

    next_raw_refresh, next_record = await _issue_refresh_token(session=session, user_id=user.id)
    existing.revoked_at = now
    existing.replaced_by_id = next_record.id

    access_token, expires_in = create_access_token(user_id=user.id, role=user.role)
    return TokenPair(
        access_token=access_token,
        expires_in=expires_in,
        raw_refresh_token=next_raw_refresh,
    )


async def revoke_refresh_token(session: AsyncSession, raw_token: str | None) -> None:
    if not raw_token:
        return

    token_hash = hash_refresh_token(raw_token)
    result = await session.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
        )
    )
    token_row = result.scalar_one_or_none()
    if token_row is not None:
        token_row.revoked_at = datetime.now(UTC)
