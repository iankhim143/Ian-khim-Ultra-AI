"""Typed application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Centralized configuration for local PC and own-server deployments."""

    model_config = SettingsConfigDict(
        env_file=str(WORKSPACE_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "IANKHIM ULTRA"
    app_tagline: str = "Your Roblox Development Intelligence"
    app_version: str = "0.10.0"
    environment: Literal["development", "production", "test"] = "development"
    deployment_mode: Literal["local", "server"] = "local"

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    data_dir: Path = WORKSPACE_ROOT / "data"
    database_path: Path = WORKSPACE_ROOT / "data" / "iankhim_ultra.db"
    knowledge_dir: Path = WORKSPACE_ROOT / "knowledge"
    exports_dir: Path = WORKSPACE_ROOT / "exports"
    models_dir: Path = WORKSPACE_ROOT / "data" / "models"
    logs_dir: Path = WORKSPACE_ROOT / "data" / "logs"

    inference_provider: Literal["ollama", "llamacpp"] = "ollama"
    ollama_base_url: str = "http://127.0.0.1:11434"
    llamacpp_base_url: str = "http://127.0.0.1:8080"
    default_model: str = "qwen2.5-coder:3b"

    inference_device: Literal["cpu", "gpu"] = "cpu"
    hardware_profile: Literal[
        "low_ram_cpu", "legacy_cpu", "modern_cpu", "workstation_high", "custom"
    ] = "legacy_cpu"
    inference_threads: int = Field(default=4, ge=1, le=64)
    inference_context_length: int = Field(default=4096, ge=512, le=32768)
    inference_max_tokens: int = Field(default=1024, ge=64, le=8192)
    inference_gpu_layers: int = Field(default=0, ge=0, le=128)
    inference_timeout_seconds: int = Field(default=180, ge=10, le=900)
    ollama_keep_alive: str = "5m"

    server_access_token: str = ""

    @field_validator(
        "data_dir",
        "database_path",
        "knowledge_dir",
        "exports_dir",
        "models_dir",
        "logs_dir",
        mode="before",
    )
    @classmethod
    def _resolve_relative_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            return (WORKSPACE_ROOT / path).resolve()
        return path

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed, non-empty CORS origin URLs."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def has_server_token(self) -> bool:
        """Indicate whether an optional server token is configured without exposing it."""
        return bool(self.server_access_token.strip())

    def ensure_runtime_directories(self) -> None:
        """Ensure required workspace runtime folders exist."""
        for directory in (
            self.data_dir,
            self.knowledge_dir,
            self.exports_dir,
            self.models_dir,
            self.logs_dir,
            self.database_path.parent,
        ):
            directory.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
