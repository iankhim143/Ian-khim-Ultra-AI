"""Health and system status endpoints."""

import platform
import sys

from fastapi import APIRouter, Depends, Request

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
        phase="phase-4-inference",
        deployment_mode=settings.deployment_mode,
    )


@router.get("/system/info", response_model=SystemInfoResponse, summary="Sanitized runtime info")
def get_system_info(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> SystemInfoResponse:
    """Return non-sensitive runtime configuration and host environment metadata."""
    db = getattr(request.app.state, "db", None)
    database_ready = isinstance(db, DatabaseManager) and db.is_ready
    return SystemInfoResponse(
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        deployment_mode=settings.deployment_mode,
        inference_provider=settings.inference_provider,
        inference_device=settings.inference_device,
        inference_threads=settings.inference_threads,
        inference_context_length=settings.inference_context_length,
        inference_gpu_layers=settings.inference_gpu_layers,
        default_model=settings.default_model,
        server_token_configured=settings.has_server_token,
        database_ready=database_ready,
        python_version=sys.version.split()[0],
        platform=platform.platform(),
    )
