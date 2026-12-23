from __future__ import annotations


class ModelNotFoundError(LookupError):
    """Active or requested LLMModel was not found for the user."""


class ProviderConfigError(RuntimeError):
    """Provider credentials, base URL, or decryption configuration is invalid."""