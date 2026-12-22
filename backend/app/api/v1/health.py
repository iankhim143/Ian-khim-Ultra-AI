"""Health and system status endpoints."""

import platform
import sys

from fastapi import APIRouter, Depends, Request

from app.ai.service import InferenceService
from app.core.config import Settings, get_settings
from app.db.connection import DatabaseManager
from app.schemas.health import HealthResponse, SystemInfoResponse

router = APIRouter(tags=["foundation"])


@router.get("/health", response_model=HealthResponse, summary="Health check")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service liveness and deployment identity."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        tagline=settings.app_tagline,
        version=settings.app_version,
        phase="phase-10-studio-integration",
        deployment_mode=settings.deployment_mode,
    )


@router.get("/system/info", response_model=SystemInfoResponse, summary="Sanitized runtime info")
def get_system_info(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> SystemInfoResponse:
    """Return non-sensitive runtime metadata synced with persisted SQLite preferences."""
    db = getattr(request.app.state, "db", None)
    database_ready = isinstance(db, DatabaseManager) and db.is_ready
    if database_ready:
        cfg = InferenceService(settings=settings, db=db).resolve_config()
        provider = cfg.provider
        threads = cfg.threads
        context_length = cfg.context_length
        gpu_layers = cfg.gpu_layers
        default_model = cfg.default_model
    else:
        provider = settings.inference_provider
        threads = settings.inference_threads
        context_length = settings.inference_context_length
        gpu_layers = settings.inference_gpu_layers
        default_model = settings.default_model

    return SystemInfoResponse(
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        deployment_mode=settings.deployment_mode,
        inference_provider=provider,  # type: ignore[arg-type]
        inference_device=settings.inference_device,
        inference_threads=threads,
        inference_context_length=context_length,
        inference_gpu_layers=gpu_layers,
        default_model=default_model,
        server_token_configured=settings.has_server_token,
        database_ready=database_ready,
        python_version=sys.version.split()[0],
        platform=platform.platform(),
    )
