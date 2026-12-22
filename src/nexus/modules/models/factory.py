from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from nexus.modules.models.schemas import ProviderType

OPENROUTER_DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_DEFAULT_HEADERS = {
    "HTTP-Referer": "https://nexus.local",
    "X-Title": "Nexus AI",
}


class UnsupportedProviderError(ValueError):
    """Raised when a provider type is not supported by the factory."""


def build_chat_model(
    *,
    provider: ProviderType,
    model_identifier: str,
    api_key: str | None,
    base_url: str | None,
    temperature: float,
    max_tokens: int,
    timeout_seconds: float,
    max_retries: int,
    streaming: bool = False,
) -> BaseChatModel:
    """Instantiate a configured LangChain chat model adapter for the given provider."""
    match provider:
        case ProviderType.OPENAI:
            return ChatOpenAI(
                model=model_identifier,
                api_key=api_key,
                base_url=base_url,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout_seconds,
                max_retries=max_retries,
                streaming=streaming,
            )
        case ProviderType.OPENROUTER:
            return ChatOpenAI(
                model=model_identifier,
                api_key=api_key,
                base_url=base_url or OPENROUTER_DEFAULT_BASE_URL,
                default_headers=OPENROUTER_DEFAULT_HEADERS,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout_seconds,
                max_retries=max_retries,
                streaming=streaming,
            )
        case ProviderType.GEMINI:
            return ChatGoogleGenerativeAI(
                model=model_identifier,
                api_key=api_key,
                temperature=temperature,
                max_output_tokens=max_tokens,
                timeout=timeout_seconds,
                max_retries=max_retries,
            )
        case ProviderType.ANTHROPIC:
            return ChatAnthropic(
                model=model_identifier,
                api_key=api_key,
                base_url=base_url,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout_seconds,
                max_retries=max_retries,
                streaming=streaming,
            )
        case ProviderType.OLLAMA:
            return ChatOllama(
                model=model_identifier,
                base_url=base_url or "http://localhost:11434",
                temperature=temperature,
                num_predict=max_tokens,
            )
        case ProviderType.HUGGINGFACE:
            endpoint = HuggingFaceEndpoint(
                model=model_identifier,
                repo_id=model_identifier,
                huggingfacehub_api_token=api_key,
                temperature=temperature,
                max_new_tokens=max_tokens,
                timeout=timeout_seconds,
            )
            return ChatHuggingFace(llm=endpoint)
        case _:
            raise UnsupportedProviderError(f"Unsupported LLM provider: {provider}")
