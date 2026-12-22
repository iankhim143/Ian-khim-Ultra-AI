"""Authorized local Roblox Studio Bridge session & safe synchronization engine."""

from dataclasses import dataclass, field
import hashlib
import hmac
import secrets
from typing import Literal

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.core.validators import normalize_virtual_file_path
from app.schemas.projects import ProjectFileResponse, ScriptType
from app.schemas.studio import (
    BridgeState,
    ConflictResolution,
    StudioBridgeStatusResponse,
    StudioEnableResponse,
    StudioFileSnapshotItem,
    StudioSessionInfoResponse,
    StudioSyncApplyRequest,
    StudioSyncApplyResponse,
    StudioSyncFilePayload,
    StudioSyncPreviewItem,
    StudioSyncPreviewResponse,
    SyncAction,
)
from app.services.common import utc_now_iso

STUDIO_SYNC_DISCLAIMER = (
    "Synchronization only writes files you explicitly approve inside Roblox Studio. "
    "Scripts are never executed automatically and remain unverified until tested in Play Solo."
)

STUDIO_SETUP_INSTRUCTIONS = [
    "Click 'Enable Local Bridge' in IANKHIM ULTRA to generate a temporary localhost pairing token.",
    "Download 'IANKHIM_ULTRA_StudioBridge.lua' from the Studio Bridge page.",
    "Place it in your local Roblox Studio Plugins folder (Plugins tab -> Plugins Folder) or save it as a Local Plugin.",
    "When prompted by Roblox Studio, explicitly allow HTTP Requests to http://127.0.0.1:8000.",
    "Paste the pairing token into the plugin widget, click Connect, select a project, preview diffs, and approve files to sync.",
]

STUDIO_SECURITY_NOTES = [
    "Localhost-only by default (127.0.0.1 / ::1); remote connections are rejected.",
    "Pairing token is generated only on user action and revoked immediately on Disconnect.",
    "Only virtual paths inside the selected SQLite project are exposed — zero arbitrary filesystem access.",
    "No generated script is ever executed automatically; Studio writes use ChangeHistoryService undo waypoints.",
]


def sha256_text(content: str) -> str:
    """Return hex SHA-256 digest of UTF-8 text."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


@dataclass
class ActiveStudioSession:
    client_name: str
    studio_version: str | None
    plugin_version: str | None
    connected_at: str
    last_heartbeat_at: str
    selected_project_id: str | None = None


@dataclass
class StudioBridgeManager:
    """In-memory state manager for explicit user-controlled Studio Bridge pairing."""

    enabled: bool = False
    pairing_token: str | None = None
    explicitly_disconnected: bool = False
    session: ActiveStudioSession | None = None
    last_sync: dict[str, object] | None = None
    # Tracks last hash synced per project so true conflicts can be detected cleanly.
    last_synced_hashes: dict[str, dict[str, str]] = field(default_factory=dict)

    def current_state(self) -> BridgeState:
        if self.session is not None and self.enabled:
            return "connected"
        if self.enabled and self.pairing_token:
            return "waiting_for_studio"
        if self.explicitly_disconnected:
            return "disconnected"
        return "disabled"

    def status(self) -> StudioBridgeStatusResponse:
        session_info = (
            StudioSessionInfoResponse(
                client_name=self.session.client_name,
                studio_version=self.session.studio_version,
                plugin_version=self.session.plugin_version,
                connected_at=self.session.connected_at,
                last_heartbeat_at=self.session.last_heartbeat_at,
                selected_project_id=self.session.selected_project_id,
            )
            if self.session is not None
            else None
        )
        return StudioBridgeStatusResponse(
            state=self.current_state(),
            localhost_only=True,
            bridge_enabled=self.enabled,
            token_configured=bool(self.pairing_token),
            connected=(self.session is not None and self.enabled),
            session=session_info,
            studio_runtime_verified=False,
            setup_instructions=STUDIO_SETUP_INSTRUCTIONS,
            security_notes=STUDIO_SECURITY_NOTES,
            last_sync=self.last_sync,
        )

    def enable(self, localhost_url: str) -> StudioEnableResponse:
        token = secrets.token_urlsafe(24)
        self.enabled = True
        self.explicitly_disconnected = False
        self.pairing_token = token
        self.session = None
        return StudioEnableResponse(
            state="waiting_for_studio",
            pairing_token=token,
            token_hint=f"{token[:4]}…{token[-4:]}",
            expires_note="Valid until you click Disconnect or restart the backend server.",
            localhost_url=localhost_url,
            setup_instructions=STUDIO_SETUP_INSTRUCTIONS,
        )

    def disconnect(self) -> StudioBridgeStatusResponse:
        self.enabled = False
        self.pairing_token = None
        self.session = None
        self.explicitly_disconnected = True
        return self.status()

    def verify_plugin_token(self, provided_token: str | None) -> bool:
        if not self.enabled or not self.pairing_token or not provided_token:
            return False
        return hmac.compare_digest(provided_token.strip(), self.pairing_token)

    def connect_plugin(
        self,
        *,
        client_name: str,
        studio_version: str | None,
        plugin_version: str | None,
        selected_project_id: str | None,
    ) -> StudioBridgeStatusResponse:
        now = utc_now_iso()
        self.session = ActiveStudioSession(
            client_name=client_name.strip(),
            studio_version=studio_version.strip() if studio_version else None,
            plugin_version=plugin_version.strip() if plugin_version else None,
            connected_at=now,
            last_heartbeat_at=now,
            selected_project_id=selected_project_id,
        )
        return self.status()

    def heartbeat(self, selected_project_id: str | None = None) -> StudioBridgeStatusResponse:
        if self.session is None:
            raise NotFoundError("No active Studio plugin session.", code="studio_not_connected")
        self.session.last_heartbeat_at = utc_now_iso()
        if selected_project_id is not None:
            self.session.selected_project_id = selected_project_id
        return self.status()

    def disconnect_plugin(self) -> StudioBridgeStatusResponse:
        self.session = None
        # Keep bridge waiting or explicitly disconnected? Clear session while keeping bridge disabled if desired.
        self.explicitly_disconnected = True
        return self.status()

    def _filter_files(
        self, files: list[ProjectFileResponse], include_docs: bool
    ) -> list[ProjectFileResponse]:
        result: list[ProjectFileResponse] = []
        for f in sorted(files, key=lambda item: item.path):
            if not include_docs and f.path.startswith("docs/"):
                continue
            result.append(f)
        return result

    def preview_sync(
        self,
        *,
        project_id: str,
        project_name: str,
        files: list[ProjectFileResponse],
        studio_files: list[StudioFileSnapshotItem],
        include_docs: bool = False,
    ) -> StudioSyncPreviewResponse:
        local_files = self._filter_files(files, include_docs)
        local_map: dict[str, ProjectFileResponse] = {f.path: f for f in local_files}

        studio_map: dict[str, StudioFileSnapshotItem] = {}
        for item in studio_files:
            safe_path = normalize_virtual_file_path(item.path)
            studio_map[safe_path] = item

        baseline = self.last_synced_hashes.get(project_id, {})
        items: list[StudioSyncPreviewItem] = []

        for path, local_file in local_map.items():
            local_hash = sha256_text(local_file.content)
            local_bytes = len(local_file.content.encode("utf-8"))
            studio_item = studio_map.get(path)

            if studio_item is None:
                items.append(
                    StudioSyncPreviewItem(
                        path=path,
                        service=local_file.service,
                        script_type=local_file.script_type,
                        action="create",
                        local_hash=local_hash,
                        studio_hash=None,
                        local_bytes=local_bytes,
                        reason="File does not exist in Studio yet.",
                        requires_resolution=False,
                    )
                )
                continue

            if studio_item.content_hash == local_hash:
                items.append(
                    StudioSyncPreviewItem(
                        path=path,
                        service=local_file.service,
                        script_type=local_file.script_type,
                        action="unchanged",
                        local_hash=local_hash,
                        studio_hash=studio_item.content_hash,
                        local_bytes=local_bytes,
                        reason="Local and Studio hashes match.",
                        requires_resolution=False,
                    )
                )
                continue

            base_hash = baseline.get(path)
            is_conflict = (
                studio_item.has_local_edits
                or base_hash is None
                or (base_hash != studio_item.content_hash)
            )
            action: SyncAction = "conflict" if is_conflict else "update"
            reason = (
                "Studio version differs from last synced baseline (or has user edits); choose Skip, Keep Studio, or Overwrite Studio."
                if is_conflict
                else "Local file updated since last sync; Studio copy matches baseline."
            )
            items.append(
                StudioSyncPreviewItem(
                    path=path,
                    service=local_file.service,
                    script_type=local_file.script_type,
                    action=action,
                    local_hash=local_hash,
                    studio_hash=studio_item.content_hash,
                    local_bytes=local_bytes,
                    reason=reason,
                    requires_resolution=is_conflict,
                )
            )

        # Preserve studio-only files — never delete them automatically.
        for path, studio_item in sorted(studio_map.items()):
            if path in local_map:
                continue
            service = path.split("/", 1)[0]
            stype: ScriptType = studio_item.script_type or "ModuleScript"
            items.append(
                StudioSyncPreviewItem(
                    path=path,
                    service=service,
                    script_type=stype,
                    action="studio_only",
                    local_hash=None,
                    studio_hash=studio_item.content_hash,
                    local_bytes=0,
                    reason="Exists only in Studio; preserved and never auto-deleted.",
                    requires_resolution=False,
                )
            )

        return StudioSyncPreviewResponse(
            project_id=project_id,
            project_name=project_name,
            total_local_files=len(local_files),
            create_count=sum(1 for i in items if i.action == "create"),
            update_count=sum(1 for i in items if i.action == "update"),
            unchanged_count=sum(1 for i in items if i.action == "unchanged"),
            conflict_count=sum(1 for i in items if i.action == "conflict"),
            studio_only_count=sum(1 for i in items if i.action == "studio_only"),
            items=items,
            verification_status="unverified_in_studio",
            disclaimer=STUDIO_SYNC_DISCLAIMER,
        )

    def apply_sync(
        self,
        *,
        project_id: str,
        project_name: str,
        files: list[ProjectFileResponse],
        payload: StudioSyncApplyRequest,
    ) -> StudioSyncApplyResponse:
        if not payload.user_approved:
            raise ValidationDomainError(
                "Explicit user approval (user_approved=true) is required before syncing files.",
                code="approval_required",
            )

        preview = self.preview_sync(
            project_id=project_id,
            project_name=project_name,
            files=files,
            studio_files=payload.studio_files,
            include_docs=payload.include_docs,
        )

        approved_set = {normalize_virtual_file_path(p) for p in payload.approved_paths}
        resolutions: dict[str, ConflictResolution] = {
            normalize_virtual_file_path(k): v for k, v in payload.conflict_resolutions.items()
        }
        file_map = {f.path: f for f in files}

        files_to_write: list[StudioSyncFilePayload] = []
        skipped: list[str] = []
        preserved_studio_only: list[str] = []
        baseline = self.last_synced_hashes.setdefault(project_id, {})

        for item in preview.items:
            if item.action == "studio_only":
                preserved_studio_only.append(item.path)
                continue
            if item.action == "unchanged":
                if item.local_hash:
                    baseline[item.path] = item.local_hash
                continue
            if approved_set and item.path not in approved_set:
                skipped.append(item.path)
                continue

            local_file = file_map[item.path]
            local_hash = sha256_text(local_file.content)

            if item.action == "conflict":
                choice = resolutions.get(item.path, "skip")
                if choice in ("skip", "keep_studio"):
                    skipped.append(item.path)
                    continue
                action: Literal["create", "update", "overwrite_studio"] = "overwrite_studio"
            elif item.action == "create":
                action = "create"
            else:
                action = "update"

            files_to_write.append(
                StudioSyncFilePayload(
                    path=local_file.path,
                    service=local_file.service,
                    script_type=local_file.script_type,
                    action=action,
                    content_hash=local_hash,
                    content=local_file.content,
                )
            )
            baseline[local_file.path] = local_hash

        now = utc_now_iso()
        summary = (
            f"Prepared {len(files_to_write)} approved file(s) for Studio sync "
            f"({len(skipped)} skipped, {len(preserved_studio_only)} Studio-only preserved). "
            "No scripts were executed automatically."
        )
        self.last_sync = {
            "project_id": project_id,
            "project_name": project_name,
            "applied_at": now,
            "written_count": len(files_to_write),
            "skipped_count": len(skipped),
            "preserved_studio_only_count": len(preserved_studio_only),
        }
        return StudioSyncApplyResponse(
            project_id=project_id,
            project_name=project_name,
            applied_at=now,
            files_to_write=files_to_write,
            skipped_paths=skipped,
            preserved_studio_only_paths=preserved_studio_only,
            auto_executed=False,
            verification_status="unverified_in_studio",
            summary=summary,
        )
