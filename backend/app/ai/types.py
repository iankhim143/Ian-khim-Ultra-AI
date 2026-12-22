"""Typed contracts for provider-independent local AI inference."""

from dataclasses import dataclass, field
from typing import Literal

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True)
class ChatMessage:
    """Single message sent to an inference provider."""

    role: Role
    content: str


@dataclass(frozen=True)
class InferenceOptions:
    """Normalized generation options mapped onto provider-specific fields."""

    model: str
    temperature: float = 0.2
    max_tokens: int = 1024
    context_length: int = 4096
    threads: int = 4
    gpu_layers: int = 0
    timeout_seconds: float = 180.0
    keep_alive: str = "5m"


@dataclass(frozen=True)
class ModelInfo:
    """Metadata describing an already-installed local model."""

    name: str
    provider: str
    size_bytes: int | None = None
    parameter_size: str | None = None
    quantization: str | None = None
    family: str | None = None
    modified_at: str | None = None


@dataclass(frozen=True)
class ProviderStatus:
    """Result of probing a local inference provider (never loads or pulls models)."""

    provider: str
    available: bool
    base_url: str
    configured_model: str
    model_available: bool
    latency_ms: float | None = None
    error_code: str | None = None
    error_message: str | None = None
    models: list[ModelInfo] = field(default_factory=list)


@dataclass(frozen=True)
class InferenceResponse:
    """Normalized non-streaming response from a local inference provider."""

    content: str
    model: str
    provider: str
    done_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    duration_ms: float | None = None
    verified: bool = False


@dataclass(frozen=True)
class StreamChunk:
    """Single incremental token or terminal event from a streaming completion."""

    delta: str = ""
    done: bool = False
    model: str = ""
    provider: str = ""
    done_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    error_code: str | None = None
    error_message: str | None = None
