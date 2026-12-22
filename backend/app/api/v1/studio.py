"""REST endpoints for Phase 10 Roblox Studio Integration (authorized localhost bridge)."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.config import Settings, get_settings
from app.db.connection import DatabaseManager
from app.db.dependencies import get_db
from app.schemas.projects import ProjectResponse
from app.schemas.studio import (
    LuauValidationReportResponse,
    StudioBridgeStatusResponse,
    StudioEnableResponse,
    StudioHeartbeatRequest,
    StudioPluginConnectRequest,
    StudioSyncApplyRequest,
    StudioSyncApplyResponse,
    StudioSyncPreviewRequest,
    StudioSyncPreviewResponse,
)
from app.services.project_service import ProjectService
from app.studio.bridge import StudioBridgeManager
from app.studio.luau_validator import validate_project_for_studio
from app.studio.plugin_source import PLUGIN_LUAU_SOURCE

router = APIRouter(prefix="/studio", tags=["studio"])

_LOCALHOST_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})


def get_studio_bridge(request: Request) -> StudioBridgeManager:
    """Return the app-scoped StudioBridgeManager instance."""
    bridge = getattr(request.app.state, "studio_bridge", None)
    if not isinstance(bridge, StudioBridgeManager):
        bridge = StudioBridgeManager()
        request.app.state.studio_bridge = bridge
    return bridge


def _require_localhost(request: Request) -> None:
    """Enforce localhost-only access for the Studio Bridge by default."""
    client_host = request.client.host if request.client else ""
    if client_host not in _LOCALHOST_HOSTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Roblox Studio Bridge is restricted to localhost connections.",
        )


def _require_plugin_token(request: Request, bridge: StudioBridgeManager) -> None:
    """Validate X-Studio-Token header using constant-time comparison."""
    token = request.headers.get("x-studio-token", "").strip()
    if not bridge.verify_plugin_token(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked Roblox Studio pairing token.",
        )


def _project_service(db: DatabaseManager = Depends(get_db)) -> ProjectService:
    return ProjectService(db)


@router.get("/status", response_model=StudioBridgeStatusResponse)
def get_studio_status(
    request: Request,
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
) -> StudioBridgeStatusResponse:
    _require_localhost(request)
    return bridge.status()


@router.post("/session/enable", response_model=StudioEnableResponse)
def enable_studio_bridge(
    request: Request,
    settings: Settings = Depends(get_settings),
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
) -> StudioEnableResponse:
    _require_localhost(request)
    localhost_url = f"http://127.0.0.1:{settings.api_port}"
    return bridge.enable(localhost_url=localhost_url)


@router.post("/session/disconnect", response_model=StudioBridgeStatusResponse)
def disconnect_studio_bridge(
    request: Request,
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
) -> StudioBridgeStatusResponse:
    _require_localhost(request)
    return bridge.disconnect()


@router.post("/plugin/connect", response_model=StudioBridgeStatusResponse)
def plugin_connect(
    request: Request,
    payload: StudioPluginConnectRequest,
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
) -> StudioBridgeStatusResponse:
    _require_localhost(request)
    _require_plugin_token(request, bridge)
    return bridge.connect_plugin(
        client_name=payload.client_name,
        studio_version=payload.studio_version,
        plugin_version=payload.plugin_version,
        selected_project_id=payload.selected_project_id,
    )


@router.post("/plugin/heartbeat", response_model=StudioBridgeStatusResponse)
def plugin_heartbeat(
    request: Request,
    payload: StudioHeartbeatRequest,
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
) -> StudioBridgeStatusResponse:
    _require_localhost(request)
    _require_plugin_token(request, bridge)
    return bridge.heartbeat(selected_project_id=payload.selected_project_id)


@router.post("/plugin/disconnect", response_model=StudioBridgeStatusResponse)
def plugin_disconnect(
    request: Request,
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
) -> StudioBridgeStatusResponse:
    _require_localhost(request)
    _require_plugin_token(request, bridge)
    return bridge.disconnect_plugin()


@router.get("/plugin/projects", response_model=list[ProjectResponse])
def plugin_list_projects(
    request: Request,
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
    svc: ProjectService = Depends(_project_service),
) -> list[ProjectResponse]:
    _require_localhost(request)
    _require_plugin_token(request, bridge)
    return [p for p in svc.list_projects() if p.status == "active"]


@router.get("/plugin/script", summary="Download companion Roblox Studio plugin Lua source")
def download_plugin_script(request: Request) -> Response:
    _require_localhost(request)
    return Response(
        content=PLUGIN_LUAU_SOURCE,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="IANKHIM_ULTRA_StudioBridge.lua"',
            "X-Verification-Status": "unverified_in_studio",
        },
    )


@router.post(
    "/projects/{project_id}/preview",
    response_model=StudioSyncPreviewResponse,
    summary="Preview diffs and conflicts before syncing to Roblox Studio",
)
def preview_studio_sync(
    project_id: str,
    payload: StudioSyncPreviewRequest,
    request: Request,
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
    svc: ProjectService = Depends(_project_service),
) -> StudioSyncPreviewResponse:
    _require_localhost(request)
    # If the caller identifies as a plugin via header, enforce its pairing token.
    if "x-studio-token" in request.headers:
        _require_plugin_token(request, bridge)
    project = svc.get_project(project_id)
    files = svc.list_files(project_id)
    return bridge.preview_sync(
        project_id=project.id,
        project_name=project.name,
        files=files,
        studio_files=payload.studio_files,
        include_docs=payload.include_docs,
    )


@router.post(
    "/projects/{project_id}/apply",
    response_model=StudioSyncApplyResponse,
    summary="Return user-approved files for safe manual Studio sync",
)
def apply_studio_sync(
    project_id: str,
    payload: StudioSyncApplyRequest,
    request: Request,
    bridge: StudioBridgeManager = Depends(get_studio_bridge),
    svc: ProjectService = Depends(_project_service),
) -> StudioSyncApplyResponse:
    _require_localhost(request)
    if "x-studio-token" in request.headers:
        _require_plugin_token(request, bridge)
    project = svc.get_project(project_id)
    files = svc.list_files(project_id)
    return bridge.apply_sync(
        project_id=project.id,
        project_name=project.name,
        files=files,
        payload=payload,
    )


@router.post(
    "/projects/{project_id}/validate",
    response_model=LuauValidationReportResponse,
    summary="Run automated static Luau validation checks (distinct from Studio execution)",
)
def validate_project_for_studio_endpoint(
    project_id: str,
    request: Request,
    svc: ProjectService = Depends(_project_service),
) -> LuauValidationReportResponse:
    _require_localhost(request)
    project = svc.get_project(project_id)
    files = svc.list_files(project_id)
    return validate_project_for_studio(
        project_id=project.id,
        project_name=project.name,
        files=files,
    )
