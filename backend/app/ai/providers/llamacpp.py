"""Placeholder llama.cpp adapter with read-only local GGUF file discovery."""

from collections.abc import AsyncIterator
from pathlib import Path

from app.ai.base import InferenceProvider
from app.ai.exceptions import ProviderUnavailableError
from app.ai.types import (
    ChatMessage,
    InferenceOptions,
    InferenceResponse,
    ModelInfo,
    ProviderStatus,
    StreamChunk,
)


def scan_local_gguf_models(models_dir: Path | None) -> list[ModelInfo]:
    """Discover already-present .gguf files without loading or downloading anything."""
    if models_dir is None or not models_dir.exists():
        return []
    found: list[ModelInfo] = []
    for path in sorted(models_dir.glob("*.gguf")):
        if not path.is_file():
            continue
        stat = path.stat()
        found.append(
            ModelInfo(
                name=path.name,
                provider="llamacpp",
                size_bytes=stat.st_size,
                family="gguf",
            )
        )
    return found


class LlamaCppProvider(InferenceProvider):
    """Reserved adapter for llama-server (GGUF). Full runtime execution arrives in Phase 9."""

    provider_name = "llamacpp"

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        models_dir: Path | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.models_dir = models_dir

    def _not_ready_message(self) -> str:
        return (
            "The llama.cpp runtime adapter is prepared for GGUF models but not yet enabled "
            "for live generation. Switch provider to 'ollama' to run local inference."
        )

    async def health_check(self, configured_model: str) -> ProviderStatus:
        local_gguf = scan_local_gguf_models(self.models_dir)
        model_available = any(m.name == configured_model for m in local_gguf)
        return ProviderStatus(
            provider=self.provider_name,
            available=False,
            base_url=self.base_url,
            configured_model=configured_model,
            model_available=model_available,
            error_code="provider_not_implemented",
            error_message=self._not_ready_message(),
            models=local_gguf,
        )

    async def list_models(self) -> list[ModelInfo]:
        return scan_local_gguf_models(self.models_dir)

    async def generate(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> InferenceResponse:
        raise ProviderUnavailableError(
            self._not_ready_message(),
            code="provider_not_implemented",
        )

    async def stream(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> AsyncIterator[StreamChunk]:
        yield StreamChunk(
            done=True,
            model=options.model,
            provider=self.provider_name,
            error_code="provider_not_implemented",
            error_message=self._not_ready_message(),
        )
