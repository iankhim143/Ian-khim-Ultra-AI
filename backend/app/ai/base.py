"""Abstract interface that all local inference adapters must implement."""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from app.ai.types import (
    ChatMessage,
    InferenceOptions,
    InferenceResponse,
    ModelInfo,
    ProviderStatus,
    StreamChunk,
)


class InferenceProvider(ABC):
    """Provider-independent contract for self-hosted LLM runtimes."""

    provider_name: str
    base_url: str

    @abstractmethod
    async def health_check(self, configured_model: str) -> ProviderStatus:
        """Probe provider connectivity and whether configured_model is installed."""

    @abstractmethod
    async def list_models(self) -> list[ModelInfo]:
        """Return models already installed on the provider without downloading any."""

    @abstractmethod
    async def generate(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> InferenceResponse:
        """Run a non-streaming chat completion request."""

    @abstractmethod
    def stream(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> AsyncIterator[StreamChunk]:
        """Stream incremental chat completion chunks."""
