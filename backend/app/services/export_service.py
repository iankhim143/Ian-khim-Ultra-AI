"""Streaming ZIP project exporter producing Rojo-compatible Roblox layouts."""

from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile

from app.core.validators import normalize_virtual_file_path
from app.schemas.projects import (
    ProjectExportPreviewResponse,
    ProjectFileResponse,
    ProjectMemoryResponse,
    ProjectResponse,
)
from app.services.common import utc_now_iso

EXPORT_DISCLAIMER = (
    "Generated and exported scripts are unverified until opened and tested in Roblox Studio. "
    "Review RemoteEvent validation, DataStore keys, and permissions before publishing."
)

ROBLOX_SERVICE_ROOTS = frozenset(
    {
        "ReplicatedStorage",
        "ReplicatedFirst",
        "ServerScriptService",
        "ServerStorage",
        "StarterPlayer",
        "StarterGui",
        "StarterPack",
        "Workspace",
        "Lighting",
        "SoundService",
        "TextChatService",
    }
)

_STARTER_PLAYER_SUBSERVICES = frozenset({"StarterPlayerScripts", "StarterCharacterScripts"})
_SLUG_RE = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class ProjectExportBundle:
    """In-memory export artifact and its preview metadata."""

    archive_name: str
    preview: ProjectExportPreviewResponse
    zip_bytes: bytes


def slugify_project_name(name: str) -> str:
    """Produce a safe filesystem/Rojo identifier from a project name."""
    slug = _SLUG_RE.sub("-", name.strip().lower()).strip("-")
    return slug[:64] if slug else "roblox-project"


def _archive_entry_path(virtual_path: str) -> tuple[str, str]:
    """Return (zip_path, root_segment) for a normalized virtual project file path."""
    safe_path = normalize_virtual_file_path(virtual_path)
    root = safe_path.split("/", 1)[0]
    if root in ROBLOX_SERVICE_ROOTS:
        return f"src/{safe_path}", root
    if root == "docs":
        return safe_path, root
    return f"extras/{safe_path}", root


def _is_luau_file(file_item: ProjectFileResponse) -> bool:
    return file_item.path.lower().endswith((".luau", ".lua"))


def _collect_naming_notes(files: list[ProjectFileResponse]) -> list[str]:
    """Report non-blocking Rojo suffix hints when Script/LocalScript naming differs."""
    notes: list[str] = []
    for item in files:
        lower = item.path.lower()
        if not lower.endswith((".luau", ".lua")):
            continue
        if item.script_type == "Script" and not lower.endswith((".server.luau", ".server.lua")):
            notes.append(
                f"{item.path}: marked as Script; Rojo expects '*.server.luau' for server Scripts."
            )
        elif item.script_type == "LocalScript" and not lower.endswith(
            (".client.luau", ".client.lua")
        ):
            notes.append(
                f"{item.path}: marked as LocalScript; Rojo expects '*.client.luau' for LocalScripts."
            )
    return notes


def build_rojo_project_manifest(
    project: ProjectResponse,
    archive_paths: list[str],
) -> dict[str, object]:
    """Construct a valid Rojo 7 `default.project.json` mapping for present services."""
    tree: dict[str, object] = {
        "$className": "DataModel",
    }

    present_services: set[str] = set()
    starter_player_subs: set[str] = set()
    starter_player_has_direct_files = False

    for zip_path in archive_paths:
        if not zip_path.startswith("src/"):
            continue
        parts = zip_path.split("/")
        if len(parts) < 3:
            continue
        service = parts[1]
        present_services.add(service)
        if service == "StarterPlayer":
            if len(parts) >= 4 and parts[2] in _STARTER_PLAYER_SUBSERVICES:
                starter_player_subs.add(parts[2])
            else:
                starter_player_has_direct_files = True

    for service in sorted(present_services):
        if service == "StarterPlayer":
            sp_node: dict[str, object] = {"$className": "StarterPlayer"}
            if starter_player_has_direct_files:
                sp_node["$path"] = "src/StarterPlayer"
            for sub in sorted(starter_player_subs):
                sp_node[sub] = {"$path": f"src/StarterPlayer/{sub}"}
            tree["StarterPlayer"] = sp_node
        else:
            tree[service] = {"$path": f"src/{service}"}

    return {
        "name": slugify_project_name(project.name),
        "tree": tree,
    }


def generate_memories_markdown(
    project: ProjectResponse,
    memories: list[ProjectMemoryResponse],
) -> str:
    """Render persisted project architectural decisions and constraints as Markdown."""
    lines = [
        f"# Project Memory — {project.name}",
        "",
        "Persisted architectural decisions, mechanics, economy rules, security notes, and constraints.",
        "",
    ]
    if not memories:
        lines.append("_No project memories were recorded at export time._")
        return "\n".join(lines) + "\n"

    grouped: dict[str, list[ProjectMemoryResponse]] = {}
    for mem in memories:
        grouped.setdefault(mem.category, []).append(mem)

    for category in sorted(grouped.keys()):
        lines.append(f"## {category.title()}")
        lines.append("")
        for mem in grouped[category]:
            lines.append(f"### {mem.title}")
            lines.append("")
            lines.append(mem.content.strip())
            lines.append("")
    return "\n".join(lines)


def generate_export_readme(
    project: ProjectResponse,
    files: list[ProjectFileResponse],
    memories: list[ProjectMemoryResponse],
    include_memories: bool,
    naming_notes: list[str],
    exported_at: str,
) -> str:
    """Generate a clear studio-ready README for the exported ZIP archive."""
    lines = [
        f"# {project.name}",
        "",
        f"> **Exported by:** IANKHIM ULTRA  ",
        f"> **Genre:** {project.genre or 'General'}  ",
        f"> **Status:** {project.status}  ",
        f"> **Exported At (UTC):** {exported_at}  ",
        "> **Verification:** `unverified_in_studio` — review and test inside Roblox Studio.",
        "",
    ]
    if project.description:
        lines.extend([project.description, ""])

    lines.extend(
        [
            "## Quick Start (Rojo)",
            "",
            "1. Extract this archive into a local folder.",
            "2. Run `rojo serve default.project.json` in that folder (Rojo 7+).",
            "3. Connect the Rojo plugin inside Roblox Studio.",
            "4. Inspect RemoteEvents, DataStore keys, and permissions before running Play Solo / multi-client tests.",
            "",
            "## Included Files",
            "",
            f"- Source & documentation files: **{len(files)}**",
            f"- Project memories exported: **{len(memories) if include_memories else 0}**",
            "- `default.project.json` — Rojo 7 service mapping",
            "- `project-manifest.json` — Checksums, script types, and metadata",
        ]
    )
    if include_memories and memories:
        lines.append("- `MEMORY.md` — Persisted project decisions & constraints")

    if naming_notes:
        lines.extend(["", "## Rojo Naming Notes", ""])
        for note in naming_notes:
            lines.append(f"- {note}")

    lines.extend(
        [
            "",
            "## Important Disclaimer",
            "",
            EXPORT_DISCLAIMER,
            "",
        ]
    )
    return "\n".join(lines)


def build_project_export(
    project: ProjectResponse,
    files: list[ProjectFileResponse],
    memories: list[ProjectMemoryResponse],
    *,
    include_memories: bool = True,
    include_docs: bool = True,
    save_dir: Path | None = None,
) -> ProjectExportBundle:
    """Build a deterministic, traversal-safe, Rojo-compatible ZIP export bundle."""
    exported_at = utc_now_iso()
    slug = slugify_project_name(project.name)
    short_id = project.id.split("-", 1)[0][:8]
    archive_name = f"{slug}-{short_id}.zip"

    filtered_files: list[ProjectFileResponse] = []
    for item in files:
        safe_path = normalize_virtual_file_path(item.path)
        root = safe_path.split("/", 1)[0]
        if not include_docs and root == "docs":
            continue
        filtered_files.append(item)

    naming_notes = _collect_naming_notes(filtered_files)

    archive_entries: list[tuple[str, bytes]] = []
    seen_entries: set[str] = set()
    file_manifest: list[dict[str, object]] = []
    source_paths: list[str] = []
    total_content_bytes = 0
    luau_file_count = 0

    for item in sorted(filtered_files, key=lambda f: f.path):
        zip_path, _root = _archive_entry_path(item.path)
        # Ensure normalized relative entry with zero traversal.
        zip_path = normalize_virtual_file_path(zip_path)
        if zip_path in seen_entries:
            continue
        seen_entries.add(zip_path)
        encoded = item.content.encode("utf-8")
        total_content_bytes += len(encoded)
        if _is_luau_file(item):
            luau_file_count += 1
        source_paths.append(zip_path)
        archive_entries.append((zip_path, encoded))
        file_manifest.append(
            {
                "id": item.id,
                "virtual_path": item.path,
                "archive_path": zip_path,
                "service": item.service,
                "script_type": item.script_type,
                "bytes": len(encoded),
                "sha256": hashlib.sha256(encoded).hexdigest(),
                "updated_at": item.updated_at,
            }
        )

    rojo_project = build_rojo_project_manifest(project, source_paths)
    exported_memories = memories if include_memories else []

    manifest_payload = {
        "schema_version": 1,
        "exported_by": "IANKHIM ULTRA",
        "exported_at": exported_at,
        "verification_status": "unverified_in_studio",
        "disclaimer": EXPORT_DISCLAIMER,
        "project": {
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "genre": project.genre,
            "status": project.status,
            "created_at": project.created_at,
            "updated_at": project.updated_at,
        },
        "files": file_manifest,
        "memories": [
            {
                "id": mem.id,
                "category": mem.category,
                "title": mem.title,
                "content": mem.content,
                "updated_at": mem.updated_at,
            }
            for mem in exported_memories
        ],
        "naming_notes": naming_notes,
    }

    root_entries: list[tuple[str, bytes]] = [
        ("default.project.json", (json.dumps(rojo_project, indent=2) + "\n").encode("utf-8")),
        ("project-manifest.json", (json.dumps(manifest_payload, indent=2) + "\n").encode("utf-8")),
        (
            "README.md",
            generate_export_readme(
                project,
                filtered_files,
                memories,
                include_memories=include_memories,
                naming_notes=naming_notes,
                exported_at=exported_at,
            ).encode("utf-8"),
        ),
    ]
    if include_memories and memories:
        root_entries.append(
            ("MEMORY.md", generate_memories_markdown(project, memories).encode("utf-8"))
        )

    all_entries = root_entries + archive_entries
    included_paths = [entry_path for entry_path, _ in all_entries]

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for entry_path, data in all_entries:
            info = zipfile.ZipInfo(entry_path)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)
    zip_bytes = buffer.getvalue()

    if save_dir is not None:
        save_dir.mkdir(parents=True, exist_ok=True)
        resolved_dir = save_dir.resolve()
        target = (resolved_dir / archive_name).resolve()
        if target.parent != resolved_dir:
            raise ValueError("Resolved export target escaped configured exports directory.")
        target.write_bytes(zip_bytes)

    preview = ProjectExportPreviewResponse(
        project_id=project.id,
        project_name=project.name,
        archive_name=archive_name,
        file_count=len(filtered_files),
        luau_file_count=luau_file_count,
        memory_count=len(exported_memories),
        total_content_bytes=total_content_bytes,
        include_memories=include_memories,
        include_docs=include_docs,
        included_paths=included_paths,
        naming_notes=naming_notes,
        rojo_project=rojo_project,
        verification_status="unverified_in_studio",
        disclaimer=EXPORT_DISCLAIMER,
    )

    return ProjectExportBundle(archive_name=archive_name, preview=preview, zip_bytes=zip_bytes)
