from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from nexus.shared.config import get_settings
from nexus.shared.security import (
    InvalidTokenError,
    SecretDecryptionError,
    create_access_token,
    decode_access_token,
    decrypt_secret,
    encrypt_secret,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_encrypt_and_decrypt_secret() -> None:
    secret_value = "sk-test-provider-api-key-12345"
    ciphertext = encrypt_secret(secret_value)

    assert isinstance(ciphertext, bytes)
    assert ciphertext != secret_value.encode("utf-8")
    assert decrypt_secret(ciphertext) == secret_value


def test_decrypt_corrupted_secret_raises() -> None:
    with pytest.raises(SecretDecryptionError):
        decrypt_secret(b"not-a-valid-fernet-token")


def test_password_hashing_and_verification() -> None:
    raw_password = "CorrectHorseBatteryStaple!"
    hashed = hash_password(raw_password)

    assert hashed != raw_password
    assert verify_password(raw_password, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_jwt_create_and_decode_roundtrip() -> None:
    user_id = uuid4()
    token, expires_in = create_access_token(user_id=user_id, role="user")

    assert expires_in > 0
    claims = decode_access_token(token)
    assert claims.sub == user_id
    assert claims.role == "user"


def test_expired_jwt_raises_invalid_token() -> None:
    settings = get_settings()
    expired_payload = {
        "sub": str(uuid4()),
        "role": "user",
        "exp": datetime.now(UTC) - timedelta(seconds=10),
    }
    expired_token = jwt.encode(
        expired_payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(expired_token)


def test_refresh_token_generation_and_hashing() -> None:
    raw_token, token_hash, expires_at = generate_refresh_token()

    assert len(raw_token) > 20
    assert hash_refresh_token(raw_token) == token_hash
    assert expires_at is not None
