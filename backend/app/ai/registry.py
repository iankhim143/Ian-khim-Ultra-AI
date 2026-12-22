"""Factory registry for creating pluggable local inference providers."""

from pathlib import Path

import httpx

from app.ai.base import InferenceProvider
from app.ai.exceptions import ProviderUnavailableError
from app.ai.providers.llamacpp import LlamaCppProvider
from app.ai.providers.ollama import OllamaProvider


def create_inference_provider(
    provider_name: str,
    *,
    ollama_base_url: str,
    llamacpp_base_url: str,
    models_dir: Path | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> InferenceProvider:
    """Instantiate the requested local inference provider adapter."""
    normalized = provider_name.strip().lower()
    if normalized == "ollama":
        return OllamaProvider(base_url=ollama_base_url, http_client=http_client)
    if normalized == "llamacpp":
        return LlamaCppProvider(base_url=llamacpp_base_url, models_dir=models_dir)
    raise ProviderUnavailableError(
        f"Unsupported inference provider '{provider_name}'. Supported: ollama, llamacpp.",
        code="unsupported_provider",
    )
