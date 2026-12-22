"""Pydantic schemas for Phase 9 Model Management, GGUF scanning, hardware advisor, and per-mode config."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.conversations import AiMode
from app.schemas.inference import ModelInfoResponse

CompatibilityVerdict = Literal["recommended", "tight_fit", "too_large", "unknown"]
ProviderName = Literal["ollama", "llamacpp"]


class DiscoveredGgufModelResponse(BaseModel):
    filename: str
    relative_path: str
    directory_label: str
    size_bytes: int
    parameter_hint: str | None = None
    quantization_hint: str | None = None
    modified_at: str | None = None
    accessible: bool
    error: str | None = None
    is_preferred: bool = False
    compatibility: CompatibilityVerdict = "unknown"
    estimated_ram_gb: float | None = None


class GgufScanRequest(BaseModel):
    directory: str | None = Field(default=None, max_length=400)
    save_directory: bool = False


class GgufScanResponse(BaseModel):
    configured_directory: str
    resolved_directory: str | None = None
    directory_exists: bool
    accessible: bool
    error_code: str | None = None
    error_message: str | None = None
    preferred_model: str | None = None
    models: list[DiscoveredGgufModelResponse] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class PreferredGgufRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=200)


class PreferredGgufResponse(BaseModel):
    preferred_model: str
    available_in_directory: bool
    message: str


class OllamaTestRequest(BaseModel):
    base_url: str | None = Field(default=None, max_length=300)


class OllamaTestResponse(BaseModel):
    base_url: str
    binary_installed: bool
    available: bool
    configured_model: str
    model_available: bool
    latency_ms: float | None = None
    error_code: str | None = None
    error_message: str | None = None
    models: list[ModelInfoResponse] = Field(default_factory=list)
    setup_instructions: list[str] = Field(default_factory=list)


class DetectedHardwareResponse(BaseModel):
    cpu_name: str
    cpu_architecture: str
    logical_cores: int | None = None
    physical_cores: int | None = None
    ram_total_gb: float | None = None
    ram_available_gb: float | None = None
    gpu_name: str | None = None
    gpu_vram_gb: float | None = None
    os_name: str
    detection_notes: list[str] = Field(default_factory=list)


class CompatibilityEstimateRequest(BaseModel):
    model_name: str = Field(min_length=1, max_length=160)
    size_bytes: int | None = Field(default=None, ge=0)
    parameter_size: str | None = Field(default=None, max_length=24)
    quantization: str | None = Field(default=None, max_length=24)
    context_length: int = Field(default=4096, ge=512, le=32768)
    override_ram_total_gb: float | None = Field(default=None, ge=1.0, le=1024.0)
    override_vram_gb: float | None = Field(default=None, ge=0.0, le=256.0)


class CompatibilityEstimateResponse(BaseModel):
    model_name: str
    verdict: CompatibilityVerdict
    estimated_ram_gb: float | None = None
    weights_ram_gb: float | None = None
    kv_cache_gb: float | None = None
    overhead_gb: float
    usable_budget_gb: float | None = None
    headroom_gb: float | None = None
    parameter_hint: str | None = None
    quantization_hint: str | None = None
    context_length: int
    recommended_context_length: int
    recommended_gpu_layers: int
    summary: str
    reasons: list[str] = Field(default_factory=list)
    disclaimer: str


class RecommendedModelResponse(BaseModel):
    name: str
    provider: str
    parameter_size: str
    quantization: str
    approx_size_gb: float
    min_ram_gb: float
    recommended_context: int
    notes: str
    installed: bool = False


class ModeModelConfigEntry(BaseModel):
    mode_id: AiMode
    mode_name: str
    focus: str
    override_provider: ProviderName | None = None
    override_model: str | None = None
    effective_provider: ProviderName
    effective_model: str
    is_custom: bool
    available: bool
    availability_note: str
    compatibility: CompatibilityVerdict = "unknown"
    estimated_ram_gb: float | None = None


class ModeModelOverrideInput(BaseModel):
    mode_id: AiMode
    provider: ProviderName | None = None
    model: str | None = Field(default=None, max_length=120)


class ModeModelUpdateRequest(BaseModel):
    overrides: list[ModeModelOverrideInput] = Field(min_length=1, max_length=8)


class ModeModelsResponse(BaseModel):
    default_provider: ProviderName
    default_model: str
    modes: list[ModeModelConfigEntry]


class LibraryModelEntry(BaseModel):
    name: str
    provider: ProviderName
    source: Literal["ollama", "local_gguf"]
    size_bytes: int | None = None
    parameter_size: str | None = None
    quantization: str | None = None
    location: str
    available: bool
    is_preferred: bool = False
    compatibility: CompatibilityVerdict = "unknown"
    estimated_ram_gb: float | None = None


class ModelManagementOverviewResponse(BaseModel):
    hardware: DetectedHardwareResponse
    recommendations: list[RecommendedModelResponse]
    advisor_disclaimer: str
    ollama: OllamaTestResponse
    gguf: GgufScanResponse
    library: list[LibraryModelEntry]
    mode_configs: ModeModelsResponse
    auto_download_enabled: bool = False
    llamacpp_execution_ready: bool = False
