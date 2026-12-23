from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from cryptography.fernet import Fernet, InvalidToken

from nexus.shared.config import get_settings


class SecretDecryptionError(ValueError):
    """Raised when an encrypted secret cannot be decrypted with configured keys."""


class SecretCipher(Protocol):
    """Interface for reversible secret encryption/decryption."""

    def encrypt(self, plaintext: str) -> bytes: ...
    def decrypt(self, ciphertext: bytes) -> str: ...


class FernetCipher:
    """OOP Fernet secret cipher supporting primary encryption and key-rotation fallbacks."""

    def __init__(
        self,
        primary_key: str | bytes,
        fallback_keys: Sequence[str | bytes] = (),
        *,
        fallback_plaintext_keys: Mapping[str, str] | None = None,
    ) -> None:
        keys = [primary_key, *fallback_keys]
        fernets = [self._build_fernet(k) for k in keys]
        self._primary = fernets[0]
        self._all = fernets
        self._fallback_plaintext_keys = dict(fallback_plaintext_keys or {})

    @staticmethod
    def _build_fernet(key: str | bytes) -> Fernet:
        raw = key.encode("utf-8") if isinstance(key, str) else key
        return Fernet(raw)

    @classmethod
    def from_settings(
        cls,
        fallback_plaintext_keys: Mapping[str, str] | None = None,
    ) -> FernetCipher:
        settings = get_settings()
        primary = settings.encryption_key.get_secret_value()
        extra = getattr(settings, "encryption_fallback_keys", ()) or ()
        return cls(
            primary_key=primary,
            fallback_keys=extra,
            fallback_plaintext_keys=fallback_plaintext_keys,
        )

    def encrypt(self, plaintext: str) -> bytes:
        """Encrypt a plaintext secret using the primary Fernet key."""
        return self._primary.encrypt(plaintext.encode("utf-8"))

    def decrypt(self, ciphertext: bytes) -> str:
        """Decrypt ciphertext using primary or fallback Fernet keys."""
        for cipher in self._all:
            try:
                return cipher.decrypt(ciphertext).decode("utf-8")
            except InvalidToken:
                continue
        raise SecretDecryptionError("Failed to decrypt stored secret")

    def decrypt_or_fallback(
        self,
        ciphertext: bytes | None,
        *,
        fallback_key_name: str | None = None,
        allow_empty: bool = False,
    ) -> str:
        """Decrypt stored bytes, optionally falling back to an env/provider secret."""
        if ciphertext:
            return self.decrypt(ciphertext)
        if fallback_key_name:
            env_secret = self._fallback_plaintext_keys.get(fallback_key_name, "")
            if env_secret:
                return env_secret
        if allow_empty:
            return ""
        raise SecretDecryptionError("No encrypted secret or fallback key available")