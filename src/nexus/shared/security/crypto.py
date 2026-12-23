from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from pydantic import BaseModel

from nexus.shared.config import get_settings
from nexus.shared.security.fernet import (
    FernetCipher,
    SecretCipher,
    SecretDecryptionError,
)

_password_hasher = PasswordHash.recommended()


class TokenPayload(BaseModel):
    """Decoded JWT access token claims."""

    sub: UUID
    role: str
    exp: datetime


class InvalidTokenError(ValueError):
    """Raised when a JWT token is malformed, expired, or invalid."""


@lru_cache
def get_default_cipher() -> FernetCipher:
    """Return the cached settings-backed FernetCipher instance."""
    return FernetCipher.from_settings()


def encrypt_secret(plaintext: str, cipher: SecretCipher | None = None) -> bytes:
    """Encrypt a plaintext secret (such as an LLM provider API key) using Fernet."""
    active_cipher = cipher if cipher is not None else get_default_cipher()
    return active_cipher.encrypt(plaintext)


def decrypt_secret(ciphertext: bytes, cipher: SecretCipher | None = None) -> str:
    """Decrypt a Fernet-encrypted secret back to plaintext."""
    active_cipher = cipher if cipher is not None else get_default_cipher()
    try:
        return active_cipher.decrypt(ciphertext)
    except SecretDecryptionError:
        raise


def hash_password(password: str) -> str:
    """Hash a user password using Argon2."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against an Argon2 hash."""
    return _password_hasher.verify(plain_password, hashed_password)


def create_access_token(user_id: UUID, role: str) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    settings = get_settings()
    expires_delta = timedelta(minutes=settings.jwt_access_token_expire_minutes)
    expire_at = datetime.now(UTC) + expires_delta

    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": expire_at,
    }
    token = jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    return token, int(expires_delta.total_seconds())


def decode_access_token(token: str) -> TokenPayload:
    """Validate and decode a JWT access token."""
    settings = get_settings()
    try:
        raw_payload = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
        )
        return TokenPayload(
            sub=UUID(raw_payload["sub"]),
            role=str(raw_payload["role"]),
            exp=datetime.fromtimestamp(raw_payload["exp"], tz=UTC),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise InvalidTokenError("Invalid or expired access token") from exc


def generate_refresh_token() -> tuple[str, str, datetime]:
    """Generate (raw_token, sha256_hash, expires_at) for a refresh token."""
    settings = get_settings()
    raw_token = secrets.token_urlsafe(48)
    token_hash = hash_refresh_token(raw_token)
    expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)
    return raw_token, token_hash, expires_at


def hash_refresh_token(raw_token: str) -> str:
    """Return a deterministic SHA-256 hex digest for storing or looking up a refresh token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()