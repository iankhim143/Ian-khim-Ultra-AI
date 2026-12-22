"""Deterministic Roblox project validation and consistency checks (Phase 7)."""

import re

from app.core.validators import normalize_virtual_file_path
from app.schemas.builder import (
    GeneratedFileResponse,
    RemoteSpecResponse,
    ValidationIssueResponse,
    ValidationReportResponse,
)
from app.schemas.projects import ProjectFileResponse

_MAX_LUAU_LINES = 250
_ALLOWED_SERVICES = frozenset(
    {
        "ReplicatedStorage",
        "ServerScriptService",
        "ServerStorage",
        "StarterPlayer",
        "StarterPlayer/StarterPlayerScripts",
        "StarterGui",
        "Workspace",
        "docs",
    }
)
_DEPRECATED_WAIT_RE = re.compile(r"(?<![A-Za-z0-9_.:])(wait|spawn|delay)\s*\(")
_INVOKE_CLIENT_RE = re.compile(r":\s*InvokeClient\s*\(")
_SET_ASYNC_RE = re.compile(r":\s*SetAsync\s*\(")
_DATASTORE_RE = re.compile(r'GetService\s*\(\s*["\']DataStoreService["\']\s*\)')


def _is_luau(path: str) -> bool:
    return path.lower().endswith(".luau") or path.lower().endswith(".lua")


def _detect_cycles(dep_map: dict[str, list[str]]) -> list[list[str]]:
    cycles: list[list[str]] = []
    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(node: str, stack: list[str]) -> None:
        visiting.add(node)
        stack.append(node)
        for nxt in dep_map.get(node, []):
            if nxt in visiting:
                idx = stack.index(nxt)
                cycles.append([*stack[idx:], nxt])
            elif nxt not in visited and nxt in dep_map:
                _dfs(nxt, stack)
        stack.pop()
        visiting.remove(node)
        visited.add(node)

    for node in sorted(dep_map.keys()):
        if node not in visited:
            _dfs(node, [])
    return cycles


def _validate_luau_content(
    *,
    path: str,
    script_type: str,
    content: str,
    issues: list[ValidationIssueResponse],
) -> None:
    lines = content.splitlines()
    if not lines or not lines[0].strip().startswith("--!strict"):
        issues.append(
            ValidationIssueResponse(
                severity="warning",
                code="missing_strict_pragma",
                message="Luau script does not start with '--!strict'.",
                path=path,
            )
        )

    if len(lines) > _MAX_LUAU_LINES:
        issues.append(
            ValidationIssueResponse(
                severity="warning",
                code="monolithic_script_risk",
                message=(
                    f"Script has {len(lines)} lines (threshold {_MAX_LUAU_LINES}); "
                    "consider splitting responsibilities into focused ModuleScripts."
                ),
                path=path,
            )
        )

    # Check service placement rules
    if script_type == "Script" and (
        path.startswith("StarterGui/") or path.startswith("StarterPlayer/")
    ):
        issues.append(
            ValidationIssueResponse(
                severity="error",
                code="invalid_script_placement",
                message="Server Script cannot be placed inside a client container.",
                path=path,
            )
        )

    if script_type == "LocalScript" and (
        path.startswith("ServerScriptService/") or path.startswith("ServerStorage/")
    ):
        issues.append(
            ValidationIssueResponse(
                severity="error",
                code="invalid_script_placement",
                message="LocalScript cannot execute inside ServerScriptService or ServerStorage.",
                path=path,
            )
        )

    is_client_path = path.startswith("StarterGui/") or path.startswith("StarterPlayer/")
    if is_client_path and _DATASTORE_RE.search(content):
        issues.append(
            ValidationIssueResponse(
                severity="error",
                code="client_datastore_access",
                message="DataStoreService cannot be accessed from client scripts.",
                path=path,
            )
        )

    if path.startswith("ReplicatedStorage/") and _DATASTORE_RE.search(content):
        issues.append(
            ValidationIssueResponse(
                severity="error",
                code="shared_datastore_access",
                message="DataStoreService must live in ServerScriptService, not ReplicatedStorage.",
                path=path,
            )
        )

    if _INVOKE_CLIENT_RE.search(content):
        issues.append(
            ValidationIssueResponse(
                severity="warning",
                code="unsafe_invoke_client",
                message="Avoid RemoteFunction:InvokeClient; prefer FireClient to prevent stalling server threads.",
                path=path,
            )
        )

    if _SET_ASYNC_RE.search(content):
        issues.append(
            ValidationIssueResponse(
                severity="warning",
                code="prefer_update_async",
                message="Prefer UpdateAsync over SetAsync for safer DataStore persistence.",
                path=path,
            )
        )

    if _DEPRECATED_WAIT_RE.search(content):
        issues.append(
            ValidationIssueResponse(
                severity="warning",
                code="deprecated_task_api",
                message="Detected deprecated global wait/spawn/delay call; use task.wait/task.spawn/task.delay.",
                path=path,
            )
        )


def validate_generated_files(
    files: list[GeneratedFileResponse],
    *,
    remotes: list[RemoteSpecResponse] | None = None,
    existing_paths: set[str] | None = None,
) -> ValidationReportResponse:
    """Validate modularity, placement, strictness, security, and dependency integrity."""
    checks_run = [
        "unique_normalized_paths",
        "allowed_roblox_services",
        "script_placement_boundaries",
        "luau_strict_pragma",
        "monolithic_script_guard",
        "deprecated_globals_check",
        "security_remote_and_datastore_check",
        "dependency_integrity_and_cycles",
        "remote_manifest_coverage",
    ]
    issues: list[ValidationIssueResponse] = []
    seen_paths: set[str] = set()
    all_known_paths: set[str] = set(existing_paths or set())
    dep_map: dict[str, list[str]] = {}

    for f in files:
        try:
            normalized = normalize_virtual_file_path(f.path)
        except Exception as exc:
            issues.append(
                ValidationIssueResponse(
                    severity="error",
                    code="invalid_path",
                    message=str(exc),
                    path=f.path,
                )
            )
            continue

        if normalized in seen_paths:
            issues.append(
                ValidationIssueResponse(
                    severity="error",
                    code="duplicate_path",
                    message=f"Duplicate file path '{normalized}'.",
                    path=normalized,
                )
            )
        seen_paths.add(normalized)
        all_known_paths.add(normalized)
        dep_map[normalized] = list(f.depends_on)

        if f.service not in _ALLOWED_SERVICES:
            issues.append(
                ValidationIssueResponse(
                    severity="warning",
                    code="unknown_service",
                    message=f"Service '{f.service}' is outside standard Roblox builder containers.",
                    path=normalized,
                )
            )

        if _is_luau(normalized):
            _validate_luau_content(
                path=normalized,
                script_type=f.script_type,
                content=f.content,
                issues=issues,
            )

    # Modularity requirement: ensure server + shared separation.
    has_server_script = any(
        f.path.startswith("ServerScriptService/") and _is_luau(f.path) for f in files
    )
    has_shared_module = any(
        f.path.startswith("ReplicatedStorage/") and _is_luau(f.path) for f in files
    )
    if not (has_server_script and has_shared_module):
        issues.append(
            ValidationIssueResponse(
                severity="error",
                code="missing_modular_boundaries",
                message="Generated game must include both ServerScriptService and ReplicatedStorage modules.",
            )
        )

    # Dependency integrity & cycle checks
    for path, deps in dep_map.items():
        for dep in deps:
            if dep not in all_known_paths:
                issues.append(
                    ValidationIssueResponse(
                        severity="error",
                        code="missing_dependency",
                        message=f"Declared dependency '{dep}' does not exist in bundle or project.",
                        path=path,
                    )
                )

    for cycle in _detect_cycles(dep_map):
        issues.append(
            ValidationIssueResponse(
                severity="error",
                code="circular_dependency",
                message=f"Circular dependency detected: {' -> '.join(cycle)}.",
                path=cycle[0],
            )
        )

    # Verify RemoteRegistry defines every manifest remote
    if remotes:
        registry_file = next(
            (f for f in files if f.path == "ReplicatedStorage/Remotes/RemoteRegistry.luau"),
            None,
        )
        if registry_file is None:
            issues.append(
                ValidationIssueResponse(
                    severity="error",
                    code="missing_remote_registry",
                    message="Remote manifest declared, but RemoteRegistry.luau is missing.",
                )
            )
        else:
            for remote in remotes:
                if f'"{remote.name}"' not in registry_file.content:
                    issues.append(
                        ValidationIssueResponse(
                            severity="error",
                            code="unregistered_remote",
                            message=f"Manifest remote '{remote.name}' is missing from RemoteRegistry.luau.",
                            path=registry_file.path,
                        )
                    )

    error_count = sum(1 for i in issues if i.severity == "error")
    warning_count = sum(1 for i in issues if i.severity == "warning")
    return ValidationReportResponse(
        valid=(error_count == 0),
        checks_run=checks_run,
        error_count=error_count,
        warning_count=warning_count,
        issues=issues,
    )


def validate_project_files(files: list[ProjectFileResponse]) -> ValidationReportResponse:
    """Validate persisted SQLite project_files using the same Roblox consistency rules."""
    checks_run = [
        "unique_normalized_paths",
        "allowed_roblox_services",
        "script_placement_boundaries",
        "luau_strict_pragma",
        "monolithic_script_guard",
        "deprecated_globals_check",
        "security_remote_and_datastore_check",
    ]
    issues: list[ValidationIssueResponse] = []
    seen_paths: set[str] = set()

    for f in files:
        if f.path in seen_paths:
            issues.append(
                ValidationIssueResponse(
                    severity="error",
                    code="duplicate_path",
                    message=f"Duplicate file path '{f.path}'.",
                    path=f.path,
                )
            )
        seen_paths.add(f.path)

        if f.service not in _ALLOWED_SERVICES:
            issues.append(
                ValidationIssueResponse(
                    severity="warning",
                    code="unknown_service",
                    message=f"Service '{f.service}' is outside standard Roblox builder containers.",
                    path=f.path,
                )
            )

        if _is_luau(f.path):
            _validate_luau_content(
                path=f.path,
                script_type=f.script_type,
                content=f.content,
                issues=issues,
            )

    if not files:
        issues.append(
            ValidationIssueResponse(
                severity="warning",
                code="empty_project",
                message="Project has no saved files yet.",
            )
        )

    error_count = sum(1 for i in issues if i.severity == "error")
    warning_count = sum(1 for i in issues if i.severity == "warning")
    return ValidationReportResponse(
        valid=(error_count == 0),
        checks_run=checks_run,
        error_count=error_count,
        warning_count=warning_count,
        issues=issues,
    )
