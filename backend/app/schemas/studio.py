"""Pydantic schemas for Phase 10 Roblox Studio Integration (authorized local bridge)."""

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.projects import ScriptType

BridgeState = Literal["disabled", "waiting_for_studio", "connected", "disconnected"]
SyncAction = Literal["create", "update", "unchanged", "conflict", "studio_only"]
ConflictResolution = Literal["skip", "keep_studio", "overwrite_studio"]
IssueSeverity = Literal["error", "warning", "info"]


class StudioSessionInfoResponse(BaseModel):
    client_name: str
    studio_version: str | None = None
    plugin_version: str | None = None
    connected_at: str
    last_heartbeat_at: str
    selected_project_id: str | None = None


class StudioBridgeStatusResponse(BaseModel):
    state: BridgeState
    localhost_only: bool = True
    bridge_enabled: bool
    token_configured: bool
    connected: bool
    session: StudioSessionInfoResponse | None = None
    studio_runtime_verified: bool = False
    setup_instructions: list[str]
    security_notes: list[str]
    last_sync: dict[str, object] | None = None


class StudioEnableResponse(BaseModel):
    state: BridgeState
    pairing_token: str
    token_hint: str
    expires_note: str
    localhost_url: str
    setup_instructions: list[str]


class StudioPluginConnectRequest(BaseModel):
    client_name: str = Field(default="Roblox Studio", min_length=1, max_length=80)
    studio_version: str | None = Field(default=None, max_length=40)
    plugin_version: str | None = Field(default=None, max_length=40)
    selected_project_id: str | None = Field(default=None, max_length=64)


class StudioHeartbeatRequest(BaseModel):
    selected_project_id: str | None = Field(default=None, max_length=64)


class StudioFileSnapshotItem(BaseModel):
    path: str = Field(min_length=1, max_length=260)
    script_type: ScriptType | None = None
    content_hash: str = Field(min_length=8, max_length=128)
    has_local_edits: bool = False


class StudioSyncPreviewRequest(BaseModel):
    studio_files: list[StudioFileSnapshotItem] = Field(default_factory=list, max_length=500)
    include_docs: bool = False


class StudioSyncPreviewItem(BaseModel):
    path: str
    service: str
    script_type: ScriptType
    action: SyncAction
    local_hash: str | None = None
    studio_hash: str | None = None
    local_bytes: int = 0
    reason: str
    requires_resolution: bool = False


class StudioSyncPreviewResponse(BaseModel):
    project_id: str
    project_name: str
    total_local_files: int
    create_count: int
    update_count: int
    unchanged_count: int
    conflict_count: int
    studio_only_count: int
    items: list[StudioSyncPreviewItem]
    verification_status: Literal["unverified_in_studio"] = "unverified_in_studio"
    disclaimer: str


class StudioSyncApplyRequest(BaseModel):
    user_approved: bool = False
    approved_paths: list[str] = Field(default_factory=list, max_length=500)
    conflict_resolutions: dict[str, ConflictResolution] = Field(default_factory=dict)
    studio_files: list[StudioFileSnapshotItem] = Field(default_factory=list, max_length=500)
    include_docs: bool = False


class StudioSyncFilePayload(BaseModel):
    path: str
    service: str
    script_type: ScriptType
    action: Literal["create", "update", "overwrite_studio"]
    content_hash: str
    content: str


class StudioSyncApplyResponse(BaseModel):
    project_id: str
    project_name: str
    applied_at: str
    files_to_write: list[StudioSyncFilePayload]
    skipped_paths: list[str]
    preserved_studio_only_paths: list[str]
    auto_executed: bool = False
    verification_status: Literal["unverified_in_studio"] = "unverified_in_studio"
    summary: str


class LuauValidationIssueResponse(BaseModel):
    severity: IssueSeverity
    code: str
    message: str
    path: str | None = None
    line: int | None = None


class LuauValidationReportResponse(BaseModel):
    project_id: str
    project_name: str
    file_count: int
    luau_file_count: int
    valid: bool
    checks_run: list[str]
    error_count: int
    warning_count: int
    info_count: int
    issues: list[LuauValidationIssueResponse]
    remotes_found: list[str]
    check_kind: Literal["automated_static_check"] = "automated_static_check"
    studio_execution_verified: bool = False
    disclaimer: str
