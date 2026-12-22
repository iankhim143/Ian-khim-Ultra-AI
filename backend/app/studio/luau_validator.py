"""Enhanced static Luau validation for Phase 10 Studio Integration.

Clearly distinguishes automated static checks from actual Roblox Studio runtime
execution (which cannot be performed by the backend server alone).
"""

import json
import re

from app.builder.validator import validate_project_files
from app.core.validators import normalize_virtual_file_path
from app.schemas.projects import ProjectFileResponse
from app.schemas.studio import LuauValidationIssueResponse, LuauValidationReportResponse

STATIC_CHECK_DISCLAIMER = (
    "These are automated static checks performed by IANKHIM ULTRA without executing Luau "
    "in Roblox Studio. Always run Play Solo and multi-client tests inside Roblox Studio "
    "to verify runtime behavior."
)

_CLIENT_ONLY_SERVICES = frozenset({"UserInputService", "ContextActionService", "GuiService"})
_SERVER_ONLY_SERVICES = frozenset({"DataStoreService", "MemoryStoreService", "MessagingService"})
_BLOCK_OPEN_RE = re.compile(r"\b(function|then|do|repeat)\b")
_BLOCK_CLOSE_RE = re.compile(r"\b(end|until)\b")
_REQUIRE_CALL_RE = re.compile(r"\brequire\s*\(([^)]+)\)")
_STRING_LITERAL_RE = re.compile(r"""["']([A-Za-z][A-Za-z0-9_]{1,64})["']""")
_REMOTE_REF_RE = re.compile(
    r"""(?:WaitForChild|FindFirstChild)\s*\(\s*["']([A-Za-z][A-Za-z0-9_]{1,64})["']\s*\)"""
)
_GET_SERVICE_RE = re.compile(r"""game\s*:\s*GetService\s*\(\s*["']([A-Za-z]+)["']\s*\)""")
_FIRE_ALL_CLIENTS_RE = re.compile(r":\s*FireAllClients\s*\(")
_FIRE_CLIENT_RE = re.compile(r":\s*FireClient\s*\(")


def _strip_comments_and_strings(source: str) -> tuple[str, list[tuple[str, int, str]]]:
    """Strip Luau comments & string literals while checking unclosed quotes/comments."""
    syntax_issues: list[tuple[str, int, str]] = []
    out: list[str] = []
    i = 0
    n = len(source)
    line = 1

    while i < n:
        ch = source[i]
        # Long comment --[[ ... ]]
        if ch == "-" and i + 3 < n and source[i : i + 4] == "--[[":
            end_idx = source.find("]]", i + 4)
            if end_idx == -1:
                syntax_issues.append(("unclosed_block_comment", line, "Unclosed block comment '--[['."))
                break
            chunk = source[i : end_idx + 2]
            line += chunk.count("\n")
            out.append("\n" * chunk.count("\n"))
            i = end_idx + 2
            continue
        # Line comment -- ...
        if ch == "-" and i + 1 < n and source[i + 1] == "-":
            end_idx = source.find("\n", i + 2)
            if end_idx == -1:
                break
            i = end_idx
            continue
        # Long string [[ ... ]]
        if ch == "[" and i + 1 < n and source[i + 1] == "[":
            end_idx = source.find("]]", i + 2)
            if end_idx == -1:
                syntax_issues.append(("unclosed_long_string", line, "Unclosed long string '[['."))
                break
            chunk = source[i : end_idx + 2]
            line += chunk.count("\n")
            out.append("\n" * chunk.count("\n"))
            i = end_idx + 2
            continue
        # Quoted string "..." or '...'
        if ch in ('"', "'"):
            quote = ch
            start_line = line
            i += 1
            closed = False
            while i < n:
                c = source[i]
                if c == "\\":
                    i += 2
                    continue
                if c == "\n":
                    syntax_issues.append(
                        ("unclosed_string", start_line, f"Unclosed {quote} string literal.")
                    )
                    out.append("\n")
                    line += 1
                    i += 1
                    closed = True
                    break
                if c == quote:
                    closed = True
                    i += 1
                    break
                i += 1
            if not closed:
                syntax_issues.append(
                    ("unclosed_string", start_line, f"Unclosed {quote} string literal at EOF.")
                )
            continue

        if ch == "\n":
            line += 1
        out.append(ch)
        i += 1

    return "".join(out), syntax_issues


def _check_balanced_delimiters(path: str, stripped: str, issues: list[LuauValidationIssueResponse]) -> None:
    pairs = {"(": ")", "{": "}", "[": "]"}
    closing = {v: k for k, v in pairs.items()}
    stack: list[tuple[str, int]] = []
    line = 1
    for ch in stripped:
        if ch == "\n":
            line += 1
        elif ch in pairs:
            stack.append((ch, line))
        elif ch in closing:
            if not stack or stack[-1][0] != closing[ch]:
                issues.append(
                    LuauValidationIssueResponse(
                        severity="error",
                        code="unbalanced_delimiter",
                        message=f"Unexpected closing '{ch}' delimiter.",
                        path=path,
                        line=line,
                    )
                )
                return
            stack.pop()
    if stack:
        opener, open_line = stack[-1]
        issues.append(
            LuauValidationIssueResponse(
                severity="error",
                code="unbalanced_delimiter",
                message=f"Unclosed '{opener}' delimiter opened on line {open_line}.",
                path=path,
                line=open_line,
            )
        )


def _check_block_balance(path: str, stripped: str, issues: list[LuauValidationIssueResponse]) -> None:
    # Approximate Luau block counter ignoring `elseif ... then` and inline `if` expressions
    lines = stripped.splitlines()
    opens = 0
    closes = 0
    for raw in lines:
        trimmed = raw.strip()
        if not trimmed:
            continue
        # Remove `elseif ... then` so it doesn't double-count the enclosing `if`
        normalized = re.sub(r"\belseif\b.*?\bthen\b", "", trimmed)
        # Skip inline ternary `if cond then a else b` (no trailing block)
        if re.search(r"\bif\b.+\bthen\b.+\belse\b", normalized) and "end" not in normalized:
            continue
        # Also ignore single-line `for ... do ... end` imbalance? Those cancel out cleanly.
        line_opens = len(_BLOCK_OPEN_RE.findall(normalized))
        line_closes = len(_BLOCK_CLOSE_RE.findall(normalized))
        opens += line_opens
        closes += line_closes

    if opens != closes:
        issues.append(
            LuauValidationIssueResponse(
                severity="warning",
                code="possible_block_mismatch",
                message=(
                    f"Heuristic block count mismatch ({opens} openers vs {closes} closers). "
                    "Verify in Roblox Studio Script Editor."
                ),
                path=path,
            )
        )


def _extract_module_basenames(files: list[ProjectFileResponse]) -> set[str]:
    names: set[str] = set()
    for f in files:
        if not f.path.lower().endswith((".luau", ".lua")):
            continue
        leaf = f.path.rsplit("/", 1)[-1]
        base = re.sub(r"\.(server|client)?\.?(luau|lua)$", "", leaf, flags=re.IGNORECASE)
        base = base.rstrip(".")
        if base:
            names.add(base)
    return names


def _extract_declared_remotes(files: list[ProjectFileResponse]) -> set[str]:
    declared: set[str] = set()
    for f in files:
        if f.path.endswith("RemoteRegistry.luau"):
            for match in _STRING_LITERAL_RE.findall(f.content):
                if match not in {
                    "RemoteEvent",
                    "RemoteFunction",
                    "UnreliableRemoteEvent",
                    "ReplicatedStorage",
                    "Remotes",
                    "Folder",
                }:
                    declared.add(match)
        elif f.path.endswith("REMOTES_MANIFEST.json"):
            try:
                data = json.loads(f.content)
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and isinstance(item.get("name"), str):
                            declared.add(item["name"])
                elif isinstance(data, dict):
                    remotes_list = data.get("remotes")
                    if isinstance(remotes_list, list):
                        for item in remotes_list:
                            if isinstance(item, dict) and isinstance(item.get("name"), str):
                                declared.add(item["name"])
            except ValueError:
                pass
    return declared


def validate_project_for_studio(
    *,
    project_id: str,
    project_name: str,
    files: list[ProjectFileResponse],
) -> LuauValidationReportResponse:
    """Run Phase 7 base checks plus Phase 10 static Luau syntax, module, and remote checks."""
    base = validate_project_files(files)
    issues: list[LuauValidationIssueResponse] = [
        LuauValidationIssueResponse(
            severity=i.severity,
            code=i.code,
            message=i.message,
            path=i.path,
        )
        for i in base.issues
    ]

    checks_run = list(base.checks_run) + [
        "path_traversal_guard",
        "luau_delimiter_and_string_syntax",
        "luau_block_balance_heuristic",
        "require_module_resolution",
        "client_server_service_boundaries",
        "remote_reference_cross_check",
    ]

    module_names = _extract_module_basenames(files)
    declared_remotes = _extract_declared_remotes(files)
    luau_files = [f for f in files if f.path.lower().endswith((".luau", ".lua"))]

    for f in files:
        try:
            normalize_virtual_file_path(f.path)
        except Exception as exc:
            issues.append(
                LuauValidationIssueResponse(
                    severity="error",
                    code="invalid_project_path",
                    message=str(exc),
                    path=f.path,
                )
            )

    for f in luau_files:
        stripped, syntax_errs = _strip_comments_and_strings(f.content)
        for code, line_no, msg in syntax_errs:
            issues.append(
                LuauValidationIssueResponse(
                    severity="error",
                    code=code,
                    message=msg,
                    path=f.path,
                    line=line_no,
                )
            )
        _check_balanced_delimiters(f.path, stripped, issues)
        _check_block_balance(f.path, stripped, issues)

        is_client = f.path.startswith(("StarterGui/", "StarterPlayer/")) or f.script_type == "LocalScript"
        is_server = f.path.startswith(("ServerScriptService/", "ServerStorage/")) or f.script_type == "Script"

        for svc_name in set(_GET_SERVICE_RE.findall(f.content)):
            if is_client and svc_name in _SERVER_ONLY_SERVICES:
                issues.append(
                    LuauValidationIssueResponse(
                        severity="error",
                        code="server_only_service_on_client",
                        message=f"Server-only service '{svc_name}' referenced from client script.",
                        path=f.path,
                    )
                )
            elif is_server and svc_name in _CLIENT_ONLY_SERVICES:
                issues.append(
                    LuauValidationIssueResponse(
                        severity="error",
                        code="client_only_service_on_server",
                        message=f"Client-only service '{svc_name}' referenced from server script.",
                        path=f.path,
                    )
                )

        if is_client and (_FIRE_ALL_CLIENTS_RE.search(f.content) or _FIRE_CLIENT_RE.search(f.content)):
            issues.append(
                LuauValidationIssueResponse(
                    severity="error",
                    code="server_remote_method_on_client",
                    message="Client scripts cannot call FireClient/FireAllClients; use FireServer instead.",
                    path=f.path,
                )
            )

        # Check require(...) references pointing at child module names
        for expr in _REQUIRE_CALL_RE.findall(f.content):
            # Look for WaitForChild("Name") or trailing `.Name`
            child_hits = _STRING_LITERAL_RE.findall(expr)
            if child_hits:
                target_name = child_hits[-1]
                if target_name not in module_names:
                    issues.append(
                        LuauValidationIssueResponse(
                            severity="warning",
                            code="missing_required_module",
                            message=(
                                f"require(...) references module '{target_name}', which was not found in project files."
                            ),
                            path=f.path,
                        )
                    )
            else:
                dot_match = re.search(r"\.([A-Za-z][A-Za-z0-9_]*)\s*$", expr.strip())
                if dot_match:
                    target_name = dot_match.group(1)
                    if target_name not in ("Parent", "Script") and target_name not in module_names:
                        issues.append(
                            LuauValidationIssueResponse(
                                severity="warning",
                                code="missing_required_module",
                                message=(
                                    f"require(...) references module '{target_name}', which was not found in project files."
                                ),
                                path=f.path,
                            )
                        )

        # Cross-check Remote references if project defines remotes
        if declared_remotes and not f.path.endswith("RemoteRegistry.luau"):
            if "Remotes" in f.content:
                for ref in _REMOTE_REF_RE.findall(f.content):
                    if ref not in ("Remotes", "RemoteEvent", "RemoteFunction", "Shared") and ref not in declared_remotes and ref not in module_names:
                        issues.append(
                            LuauValidationIssueResponse(
                                severity="info",
                                code="undeclared_remote_reference",
                                message=(
                                    f"Reference '{ref}' under Remotes is not listed in RemoteRegistry/manifest."
                                ),
                                path=f.path,
                            )
                        )

    error_count = sum(1 for i in issues if i.severity == "error")
    warning_count = sum(1 for i in issues if i.severity == "warning")
    info_count = sum(1 for i in issues if i.severity == "info")

    return LuauValidationReportResponse(
        project_id=project_id,
        project_name=project_name,
        file_count=len(files),
        luau_file_count=len(luau_files),
        valid=(error_count == 0),
        checks_run=checks_run,
        error_count=error_count,
        warning_count=warning_count,
        info_count=info_count,
        issues=issues,
        remotes_found=sorted(declared_remotes),
        check_kind="automated_static_check",
        studio_execution_verified=False,
        disclaimer=STATIC_CHECK_DISCLAIMER,
    )
