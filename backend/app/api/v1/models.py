"""REST endpoints for Phase 9 Model Management, GGUF discovery, hardware advisor, and per-mode config."""

import shutil
from urllib.parse import urlparse

from fastapi import APIRouter, Depends

from app.ai.advisor import (
    ADVISOR_DISCLAIMER,
    DetectedHardware,
    detect_hardware,
    estimate_model_compatibility,
    get_conservative_recommendations,
)
from app.ai.gguf_manager import scan_gguf_directory, validate_gguf_directory_input
from app.ai.modes import AI_MODE_REGISTRY
from app.ai.providers.ollama import OllamaProvider, _model_matches
from app.ai.service import InferenceService
from app.ai.types import ModelInfo
from app.api.v1.inference import _to_model_schema, get_inference_service
from app.core.config import WORKSPACE_ROOT, Settings, get_settings
from app.core.exceptions import NotFoundError, ValidationDomainError
from app.db.connection import DatabaseManager
from app.db.dependencies import get_db
from app.schemas.models import (
    CompatibilityEstimateRequest,
    CompatibilityEstimateResponse,
    DetectedHardwareResponse,
    DiscoveredGgufModelResponse,
    GgufScanRequest,
    GgufScanResponse,
    LibraryModelEntry,
    ModeModelConfigEntry,
    ModeModelsResponse,
    ModeModelUpdateRequest,
    ModelManagementOverviewResponse,
    OllamaTestRequest,
    OllamaTestResponse,
    PreferredGgufRequest,
    PreferredGgufResponse,
    RecommendedModelResponse,
)
from app.services.settings_service import SettingsService

router = APIRouter(prefix="/models", tags=["models"])

OLLAMA_SETUP_INSTRUCTIONS = [
    "Install Ollama manually on Windows/Linux from https://ollama.com (IANKHIM ULTRA never auto-installs it).",
    "Start the Ollama service so it listens on http://127.0.0.1:11434 (or update OLLAMA_BASE_URL in Settings).",
    "On 6–8 GB usable RAM, pull a compact model manually: ollama pull qwen2.5-coder:1.5b",
    "On 12 GB RAM CPU-first systems (e.g., i3-2100), consider: ollama pull qwen2.5-coder:3b",
    "Click 'Test Connection' above to verify Ollama and refresh your model library.",
]


def _to_hardware_schema(hw: DetectedHardware) -> DetectedHardwareResponse:
    return DetectedHardwareResponse(
        cpu_name=hw.cpu_name,
        cpu_architecture=hw.cpu_architecture,
        logical_cores=hw.logical_cores,
        physical_cores=hw.physical_cores,
        ram_total_gb=hw.ram_total_gb,
        ram_available_gb=hw.ram_available_gb,
        gpu_name=hw.gpu_name,
        gpu_vram_gb=hw.gpu_vram_gb,
        os_name=hw.os_name,
        detection_notes=list(hw.detection_notes),
    )


def _validate_base_url(raw: str) -> str:
    cleaned = raw.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationDomainError("base_url must be a valid http:// or https:// URL.")
    return cleaned


def _build_gguf_response(
    raw_dir: str | None,
    *,
    settings: Settings,
    preferred_model: str | None,
    hardware: DetectedHardware,
    context_length: int,
) -> GgufScanResponse:
    result = scan_gguf_directory(
        raw_dir,
        default_dir=settings.models_dir,
        workspace_root=WORKSPACE_ROOT,
    )
    models: list[DiscoveredGgufModelResponse] = []
    for item in result.models:
        est = estimate_model_compatibility(
            model_name=item.filename,
            size_bytes=item.size_bytes if item.size_bytes > 0 else None,
            parameter_size=item.parameter_hint,
            quantization=item.quantization_hint,
            context_length=context_length,
            hardware=hardware,
        )
        models.append(
            DiscoveredGgufModelResponse(
                filename=item.filename,
                relative_path=item.relative_path,
                directory_label=item.directory_label,
                size_bytes=item.size_bytes,
                parameter_hint=item.parameter_hint,
                quantization_hint=item.quantization_hint,
                modified_at=item.modified_at,
                accessible=item.accessible,
                error=item.error,
                is_preferred=bool(preferred_model and item.filename == preferred_model),
                compatibility=est.verdict,
                estimated_ram_gb=est.estimated_ram_gb,
            )
        )
    return GgufScanResponse(
        configured_directory=result.configured_directory,
        resolved_directory=result.resolved_directory,
        directory_exists=result.directory_exists,
        accessible=result.accessible,
        error_code=result.error_code,
        error_message=result.error_message,
        preferred_model=preferred_model,
        models=models,
        warnings=result.warnings,
    )


async def _run_ollama_test(
    base_url: str,
    configured_model: str,
    *,
    svc: InferenceService | None = None,
) -> OllamaTestResponse:
    binary_installed = shutil.which("ollama") is not None
    # Use the injected InferenceService provider when base_url matches (enables clean mocking in tests).
    if svc is not None:
        cfg = svc.resolve_config()
        if cfg.provider == "ollama" and base_url == cfg.ollama_base_url:
            provider = svc._get_provider(cfg)
            status = await provider.health_check(configured_model)
        else:
            status = await OllamaProvider(base_url=base_url).health_check(configured_model)
    else:
        status = await OllamaProvider(base_url=base_url).health_check(configured_model)

    return OllamaTestResponse(
        base_url=status.base_url,
        binary_installed=binary_installed,
        available=status.available,
        configured_model=status.configured_model,
        model_available=status.model_available,
        latency_ms=status.latency_ms,
        error_code=status.error_code,
        error_message=status.error_message,
        models=[_to_model_schema(m) for m in status.models],
        setup_instructions=[] if status.available else OLLAMA_SETUP_INSTRUCTIONS,
    )


def _build_mode_configs_response(
    *,
    svc: InferenceService,
    db: DatabaseManager,
    ollama_models: list[ModelInfo],
    ollama_available: bool,
    gguf_response: GgufScanResponse,
    hardware: DetectedHardware,
) -> ModeModelsResponse:
    cfg = svc.resolve_config()
    saved = SettingsService(db).get_all() if db.is_ready else {}
    ollama_names = [m.name for m in ollama_models]
    ollama_by_name = {m.name: m for m in ollama_models}
    gguf_by_name = {m.filename: m for m in gguf_response.models}

    entries: list[ModeModelConfigEntry] = []
    for mode_id, mode_spec in AI_MODE_REGISTRY.items():
        raw_prov = saved.get(f"mode_model_{mode_id}_provider", "").strip().lower()
        override_provider = raw_prov if raw_prov in ("ollama", "llamacpp") else None
        raw_model = saved.get(f"mode_model_{mode_id}_model", "").strip()
        override_model = raw_model or None

        eff_provider = override_provider or cfg.provider
        eff_model = override_model or cfg.default_model
        is_custom = override_provider is not None or override_model is not None

        size_bytes: int | None = None
        param_size: str | None = None
        quant: str | None = None

        if eff_provider == "ollama":
            if not ollama_available:
                available = False
                note = "Ollama service is offline."
            elif _model_matches(eff_model, ollama_names):
                available = True
                note = "Installed in Ollama."
                match_obj = ollama_by_name.get(eff_model) or ollama_by_name.get(
                    f"{eff_model}:latest"
                )
                if match_obj:
                    size_bytes = match_obj.size_bytes
                    param_size = match_obj.parameter_size
                    quant = match_obj.quantization
            else:
                available = False
                note = f"Not installed in Ollama (run: ollama pull {eff_model})."
        else:
            gguf_match = gguf_by_name.get(eff_model)
            if gguf_match and gguf_match.accessible:
                available = True
                note = "Found in local GGUF library (live llama.cpp execution not yet enabled)."
                size_bytes = gguf_match.size_bytes
                param_size = gguf_match.parameter_hint
                quant = gguf_match.quantization_hint
            elif gguf_match:
                available = False
                note = "GGUF file exists but is not readable."
            else:
                available = False
                note = f"GGUF file '{eff_model}' not found in configured directory."

        est = estimate_model_compatibility(
            model_name=eff_model,
            size_bytes=size_bytes,
            parameter_size=param_size,
            quantization=quant,
            context_length=cfg.context_length,
            hardware=hardware,
        )

        entries.append(
            ModeModelConfigEntry(
                mode_id=mode_id,  # type: ignore[arg-type]
                mode_name=mode_spec.name,
                focus=mode_spec.focus,
                override_provider=override_provider,  # type: ignore[arg-type]
                override_model=override_model,
                effective_provider=eff_provider,  # type: ignore[arg-type]
                effective_model=eff_model,
                is_custom=is_custom,
                available=available,
                availability_note=note,
                compatibility=est.verdict,
                estimated_ram_gb=est.estimated_ram_gb,
            )
        )

    return ModeModelsResponse(
        default_provider=cfg.provider,  # type: ignore[arg-type]
        default_model=cfg.default_model,
        modes=entries,
    )


@router.get("/hardware", response_model=DetectedHardwareResponse)
def get_detected_hardware() -> DetectedHardwareResponse:
    return _to_hardware_schema(detect_hardware())


@router.post("/gguf/scan", response_model=GgufScanResponse)
def scan_gguf_models(
    payload: GgufScanRequest,
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
    svc: InferenceService = Depends(get_inference_service),
) -> GgufScanResponse:
    cfg = svc.resolve_config()
    settings_svc = SettingsService(db)
    saved = settings_svc.get_all() if db.is_ready else {}
    target_dir = payload.directory if payload.directory is not None else saved.get("gguf_models_dir")

    if payload.directory is not None and payload.save_directory:
        try:
            validated = validate_gguf_directory_input(payload.directory)
        except ValueError as exc:
            raise ValidationDomainError(str(exc)) from exc
        settings_svc.upsert_many({"gguf_models_dir": validated})
        target_dir = validated

    preferred = saved.get("preferred_gguf_model") or None
    hardware = detect_hardware()
    return _build_gguf_response(
        target_dir,
        settings=settings,
        preferred_model=preferred,
        hardware=hardware,
        context_length=cfg.context_length,
    )


@router.put("/gguf/preferred", response_model=PreferredGgufResponse)
def set_preferred_gguf_model(
    payload: PreferredGgufRequest,
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
) -> PreferredGgufResponse:
    filename = payload.filename.strip()
    if "/" in filename or "\\" in filename or ".." in filename or "\x00" in filename:
        raise ValidationDomainError("Preferred GGUF model must be a plain filename without path separators.")
    if not filename.lower().endswith(".gguf"):
        raise ValidationDomainError("Preferred local model filename must end with '.gguf'.")

    settings_svc = SettingsService(db)
    saved = settings_svc.get_all() if db.is_ready else {}
    scan = scan_gguf_directory(
        saved.get("gguf_models_dir"),
        default_dir=settings.models_dir,
        workspace_root=WORKSPACE_ROOT,
    )
    available = any(m.filename == filename and m.accessible for m in scan.models)
    settings_svc.upsert_many({"preferred_gguf_model": filename})
    msg = (
        f"Saved '{filename}' as preferred local GGUF model."
        if available
        else f"Saved '{filename}' as preferred local GGUF model (file not currently present in configured directory)."
    )
    return PreferredGgufResponse(
        preferred_model=filename,
        available_in_directory=available,
        message=msg,
    )


@router.post("/ollama/test", response_model=OllamaTestResponse)
async def test_ollama_connection(
    payload: OllamaTestRequest,
    svc: InferenceService = Depends(get_inference_service),
) -> OllamaTestResponse:
    cfg = svc.resolve_config()
    url = _validate_base_url(payload.base_url) if payload.base_url else cfg.ollama_base_url
    return await _run_ollama_test(url, cfg.default_model, svc=svc)


@router.post("/advisor/estimate", response_model=CompatibilityEstimateResponse)
def estimate_compatibility(
    payload: CompatibilityEstimateRequest,
) -> CompatibilityEstimateResponse:
    hw = detect_hardware()
    est = estimate_model_compatibility(
        model_name=payload.model_name,
        size_bytes=payload.size_bytes,
        parameter_size=payload.parameter_size,
        quantization=payload.quantization,
        context_length=payload.context_length,
        hardware=hw,
        override_ram_total_gb=payload.override_ram_total_gb,
        override_vram_gb=payload.override_vram_gb,
    )
    return CompatibilityEstimateResponse(**est.__dict__)


@router.get("/modes", response_model=ModeModelsResponse)
async def get_mode_model_configs(
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
    svc: InferenceService = Depends(get_inference_service),
) -> ModeModelsResponse:
    cfg = svc.resolve_config()
    saved = SettingsService(db).get_all() if db.is_ready else {}
    hw = detect_hardware()
    ollama_status = await _run_ollama_test(cfg.ollama_base_url, cfg.default_model, svc=svc)
    ollama_models = [
        ModelInfo(
            name=m.name,
            provider="ollama",
            size_bytes=m.size_bytes,
            parameter_size=m.parameter_size,
            quantization=m.quantization,
            family=m.family,
            modified_at=m.modified_at,
        )
        for m in ollama_status.models
    ]
    gguf_res = _build_gguf_response(
        saved.get("gguf_models_dir"),
        settings=settings,
        preferred_model=saved.get("preferred_gguf_model") or None,
        hardware=hw,
        context_length=cfg.context_length,
    )
    return _build_mode_configs_response(
        svc=svc,
        db=db,
        ollama_models=ollama_models,
        ollama_available=ollama_status.available,
        gguf_response=gguf_res,
        hardware=hw,
    )


@router.put("/modes", response_model=ModeModelsResponse)
async def update_mode_model_configs(
    payload: ModeModelUpdateRequest,
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
    svc: InferenceService = Depends(get_inference_service),
) -> ModeModelsResponse:
    settings_svc = SettingsService(db)
    to_upsert: dict[str, str] = {}
    to_delete: list[str] = []

    for item in payload.overrides:
        if item.mode_id not in AI_MODE_REGISTRY:
            raise ValidationDomainError(f"Unknown AI mode '{item.mode_id}'.")
        prov_key = f"mode_model_{item.mode_id}_provider"
        model_key = f"mode_model_{item.mode_id}_model"
        if item.provider is None:
            to_delete.append(prov_key)
        else:
            to_upsert[prov_key] = item.provider

        cleaned_model = (item.model or "").strip()
        if not cleaned_model:
            to_delete.append(model_key)
        else:
            if any(ord(ch) < 32 for ch in cleaned_model) or "\x00" in cleaned_model:
                raise ValidationDomainError(f"Invalid model name for mode '{item.mode_id}'.")
            to_upsert[model_key] = cleaned_model

    if to_upsert:
        settings_svc.upsert_many(to_upsert)
    for key in to_delete:
        try:
            settings_svc.delete_key(key)
        except NotFoundError:
            pass

    return await get_mode_model_configs(settings=settings, db=db, svc=svc)


@router.delete("/modes/{mode_id}", response_model=ModeModelsResponse)
async def reset_single_mode_model_config(
    mode_id: str,
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
    svc: InferenceService = Depends(get_inference_service),
) -> ModeModelsResponse:
    if mode_id not in AI_MODE_REGISTRY:
        raise ValidationDomainError(f"Unknown AI mode '{mode_id}'.")
    settings_svc = SettingsService(db)
    for suffix in ("provider", "model"):
        try:
            settings_svc.delete_key(f"mode_model_{mode_id}_{suffix}")
        except NotFoundError:
            pass
    return await get_mode_model_configs(settings=settings, db=db, svc=svc)


@router.post("/modes/reset", response_model=ModeModelsResponse)
async def reset_all_mode_model_configs(
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
    svc: InferenceService = Depends(get_inference_service),
) -> ModeModelsResponse:
    settings_svc = SettingsService(db)
    for mode_id in AI_MODE_REGISTRY:
        for suffix in ("provider", "model"):
            try:
                settings_svc.delete_key(f"mode_model_{mode_id}_{suffix}")
            except NotFoundError:
                pass
    return await get_mode_model_configs(settings=settings, db=db, svc=svc)


@router.get("/overview", response_model=ModelManagementOverviewResponse)
async def get_model_management_overview(
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
    svc: InferenceService = Depends(get_inference_service),
) -> ModelManagementOverviewResponse:
    cfg = svc.resolve_config()
    saved = SettingsService(db).get_all() if db.is_ready else {}
    hw = detect_hardware()
    ollama_status = await _run_ollama_test(cfg.ollama_base_url, cfg.default_model, svc=svc)
    ollama_models = [
        ModelInfo(
            name=m.name,
            provider="ollama",
            size_bytes=m.size_bytes,
            parameter_size=m.parameter_size,
            quantization=m.quantization,
            family=m.family,
            modified_at=m.modified_at,
        )
        for m in ollama_status.models
    ]
    preferred_gguf = saved.get("preferred_gguf_model") or None
    gguf_res = _build_gguf_response(
        saved.get("gguf_models_dir"),
        settings=settings,
        preferred_model=preferred_gguf,
        hardware=hw,
        context_length=cfg.context_length,
    )
    mode_configs = _build_mode_configs_response(
        svc=svc,
        db=db,
        ollama_models=ollama_models,
        ollama_available=ollama_status.available,
        gguf_response=gguf_res,
        hardware=hw,
    )

    installed_names = [m.name for m in ollama_models]
    recommendations = [
        RecommendedModelResponse(
            name=rec.name,
            provider=rec.provider,
            parameter_size=rec.parameter_size,
            quantization=rec.quantization,
            approx_size_gb=rec.approx_size_gb,
            min_ram_gb=rec.min_ram_gb,
            recommended_context=rec.recommended_context,
            notes=rec.notes,
            installed=_model_matches(rec.name, installed_names),
        )
        for rec in get_conservative_recommendations(hw)
    ]

    library: list[LibraryModelEntry] = []
    for om in ollama_models:
        est = estimate_model_compatibility(
            model_name=om.name,
            size_bytes=om.size_bytes,
            parameter_size=om.parameter_size,
            quantization=om.quantization,
            context_length=cfg.context_length,
            hardware=hw,
        )
        library.append(
            LibraryModelEntry(
                name=om.name,
                provider="ollama",
                source="ollama",
                size_bytes=om.size_bytes,
                parameter_size=om.parameter_size,
                quantization=om.quantization,
                location=ollama_status.base_url,
                available=ollama_status.available,
                is_preferred=om.name == cfg.default_model,
                compatibility=est.verdict,
                estimated_ram_gb=est.estimated_ram_gb,
            )
        )
    for gm in gguf_res.models:
        library.append(
            LibraryModelEntry(
                name=gm.filename,
                provider="llamacpp",
                source="local_gguf",
                size_bytes=gm.size_bytes,
                parameter_size=gm.parameter_hint,
                quantization=gm.quantization_hint,
                location=f"{gm.directory_label}/{gm.relative_path}",
                available=gm.accessible,
                is_preferred=gm.is_preferred,
                compatibility=gm.compatibility,
                estimated_ram_gb=gm.estimated_ram_gb,
            )
        )

    return ModelManagementOverviewResponse(
        hardware=_to_hardware_schema(hw),
        recommendations=recommendations,
        advisor_disclaimer=ADVISOR_DISCLAIMER,
        ollama=ollama_status,
        gguf=gguf_res,
        library=library,
        mode_configs=mode_configs,
        auto_download_enabled=False,
        llamacpp_execution_ready=False,
    )
