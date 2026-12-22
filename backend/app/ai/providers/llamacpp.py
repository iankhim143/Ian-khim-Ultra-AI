"""Placeholder llama.cpp adapter preserving provider-independent extensibility."""

from collections.abc import AsyncIterator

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


class LlamaCppProvider(InferenceProvider):
    """Reserved adapter for llama-server (GGUF). Full support arrives in Phase 9."""

    provider_name = "llamacpp"

    def __init__(self, base_url: str = "http://127.0.0.1:8080") -> None:
        self.base_url = base_url.rstrip("/")

    def _not_ready_message(self) -> str:
        return (
            "The llama.cpp adapter is registered for future use but not yet implemented "
            "in Phase 4. Switch provider to 'ollama' to run local inference."
        )

    async def health_check(self, configured_model: str) -> ProviderStatus:
        return ProviderStatus(
            provider=self.provider_name,
            available=False,
            base_url=self.base_url,
            configured_model=configured_model,
            model_available=False,
            error_code="provider_not_implemented",
            error_message=self._not_ready_message(),
        )

    async def list_models(self) -> list[ModelInfo]:
        raise ProviderUnavailableError(
            self._not_ready_message(),
            code="provider_not_implemented",
        )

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
