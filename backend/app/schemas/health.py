"""Health and non-secret runtime metadata schemas."""

from typing import Literal
from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Service liveness payload."""

    status: Literal["ok"]
    app_name: str
    tagline: str
    version: str
    phase: str
    deployment_mode: Literal["local", "server"]


class SystemInfoResponse(BaseModel):
    """Sanitized runtime configuration overview (no secrets)."""

    app_name: str
    version: str
    environment: str
    deployment_mode: Literal["local", "server"]
    inference_provider: Literal["ollama", "llamacpp"]
    inference_device: Literal["cpu", "gpu"]
    inference_threads: int
    inference_context_length: int
    inference_gpu_layers: int
    default_model: str
    server_token_configured: bool
    database_ready: bool
    python_version: str
    platform: str
