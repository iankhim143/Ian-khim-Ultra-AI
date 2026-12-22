"""Safe, read-only local GGUF model directory validator and scanner.

Never scans the entire computer automatically, never downloads models, never
executes unknown model files, and never performs destructive filesystem actions.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
import re

_PARAM_RE = re.compile(r"(?<!\d)(\d+(?:\.\d+)?)\s*[bB](?![a-zA-Z0-9])")
_QUANT_RE = re.compile(
    r"(IQ[1-4]_[A-Z0-9]+|Q[2-8]_[A-Z0-9_]+|Q[48]_0|F16|BF16|F32|FP16)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DiscoveredGgufModel:
    """Metadata extracted read-only from a local .gguf file."""

    filename: str
    relative_path: str
    directory_label: str
    size_bytes: int
    parameter_hint: str | None
    quantization_hint: str | None
    modified_at: str | None
    accessible: bool
    error: str | None = None


@dataclass(frozen=True)
class GgufScanResult:
    """Structured result of scanning a user-selected GGUF directory."""

    configured_directory: str
    resolved_directory: str | None
    directory_exists: bool
    accessible: bool
    error_code: str | None = None
    error_message: str | None = None
    models: list[DiscoveredGgufModel] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def validate_gguf_directory_input(raw_path: str) -> str:
    """Validate a user-supplied GGUF directory string before inspection."""
    if "\x00" in raw_path or any(ord(ch) < 32 for ch in raw_path):
        raise ValueError("Model directory path contains invalid control characters.")
    trimmed = raw_path.strip()
    if not trimmed:
        raise ValueError("Model directory path cannot be empty.")
    if len(trimmed) > 400:
        raise ValueError("Model directory path exceeds maximum length of 400 characters.")
    # Reject raw parent-traversal segments to prevent ambiguous directory escapes.
    parts = re.split(r"[/\\]+", trimmed)
    if any(part == ".." for part in parts):
        raise ValueError("Parent directory traversal ('..') is not allowed in model directory paths.")
    return trimmed


def infer_model_hints(filename: str) -> tuple[str | None, str | None]:
    """Infer approximate parameter count and quantization tag from a filename."""
    stem = Path(filename).stem
    param_match = _PARAM_RE.search(stem)
    quant_match = _QUANT_RE.search(stem)
    param_hint = f"{param_match.group(1)}B" if param_match else None
    quant_hint = quant_match.group(1).upper() if quant_match else None
    return param_hint, quant_hint


def _safe_directory_label(path: Path, workspace_root: Path | None) -> str:
    """Display a sanitized location label without unnecessarily exposing unrelated paths."""
    if workspace_root is not None:
        try:
            rel = path.resolve().relative_to(workspace_root.resolve())
            return rel.as_posix() or "."
        except ValueError:
            pass
    # Keep only the final two path components for non-workspace directories.
    parts = path.parts
    if len(parts) <= 2:
        return str(path)
    return str(Path("...") / parts[-2] / parts[-1])


def scan_gguf_directory(
    raw_directory: str | Path | None,
    *,
    default_dir: Path,
    workspace_root: Path | None = None,
    max_depth: int = 2,
    max_files: int = 200,
) -> GgufScanResult:
    """Scan a single user-selected directory (bounded depth) for .gguf files."""
    if raw_directory is None or not str(raw_directory).strip():
        target = default_dir
        configured = str(default_dir)
    else:
        configured = str(raw_directory).strip()
        try:
            validate_gguf_directory_input(configured)
        except ValueError as exc:
            return GgufScanResult(
                configured_directory=configured,
                resolved_directory=None,
                directory_exists=False,
                accessible=False,
                error_code="invalid_directory",
                error_message=str(exc),
            )
        candidate = Path(configured)
        if not candidate.is_absolute() and workspace_root is not None:
            target = workspace_root / candidate
        else:
            target = candidate

    try:
        resolved = target.resolve()
    except (OSError, RuntimeError) as exc:
        return GgufScanResult(
            configured_directory=configured,
            resolved_directory=None,
            directory_exists=False,
            accessible=False,
            error_code="invalid_directory",
            error_message=f"Could not resolve model directory: {exc}",
        )

    dir_label = _safe_directory_label(resolved, workspace_root)

    if not resolved.exists():
        return GgufScanResult(
            configured_directory=configured,
            resolved_directory=dir_label,
            directory_exists=False,
            accessible=False,
            error_code="directory_not_found",
            error_message=(
                f"Directory '{dir_label}' does not exist. Create it or choose an existing folder."
            ),
        )

    if not resolved.is_dir():
        return GgufScanResult(
            configured_directory=configured,
            resolved_directory=dir_label,
            directory_exists=True,
            accessible=False,
            error_code="not_a_directory",
            error_message=f"'{dir_label}' is not a directory.",
        )

    models: list[DiscoveredGgufModel] = []
    warnings: list[str] = []

    def _walk(current: Path, depth: int) -> None:
        if len(models) >= max_files:
            return
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name.lower())
        except PermissionError:
            warnings.append(
                f"Permission denied while reading '{_safe_directory_label(current, workspace_root)}'."
            )
            return
        except OSError as exc:
            warnings.append(
                f"Could not read '{_safe_directory_label(current, workspace_root)}': {exc}"
            )
            return

        for entry in entries:
            if len(models) >= max_files:
                warnings.append(f"Stopped scanning after {max_files} .gguf files.")
                return
            try:
                if entry.is_symlink():
                    # Do not follow symlinks outside the chosen directory.
                    continue
                if entry.is_dir():
                    if depth < max_depth:
                        _walk(entry, depth + 1)
                    continue
                if entry.suffix.lower() != ".gguf":
                    continue
                rel_path = entry.relative_to(resolved).as_posix()
                stat = entry.stat()
                param_hint, quant_hint = infer_model_hints(entry.name)
                modified_at = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
                accessible = stat.st_size >= 0
                try:
                    with entry.open("rb") as fh:
                        fh.read(4)
                except (PermissionError, OSError) as exc:
                    models.append(
                        DiscoveredGgufModel(
                            filename=entry.name,
                            relative_path=rel_path,
                            directory_label=dir_label,
                            size_bytes=stat.st_size,
                            parameter_hint=param_hint,
                            quantization_hint=quant_hint,
                            modified_at=modified_at,
                            accessible=False,
                            error=f"File is not readable: {exc}",
                        )
                    )
                    continue
                models.append(
                    DiscoveredGgufModel(
                        filename=entry.name,
                        relative_path=rel_path,
                        directory_label=dir_label,
                        size_bytes=stat.st_size,
                        parameter_hint=param_hint,
                        quantization_hint=quant_hint,
                        modified_at=modified_at,
                        accessible=accessible,
                    )
                )
            except (PermissionError, OSError) as exc:
                warnings.append(f"Skipped inaccessible entry '{entry.name}': {exc}")

    try:
        # Probe directory readability first.
        _ = list(resolved.iterdir())
    except PermissionError:
        return GgufScanResult(
            configured_directory=configured,
            resolved_directory=dir_label,
            directory_exists=True,
            accessible=False,
            error_code="permission_denied",
            error_message=f"Permission denied accessing '{dir_label}'.",
        )
    except OSError as exc:
        return GgufScanResult(
            configured_directory=configured,
            resolved_directory=dir_label,
            directory_exists=True,
            accessible=False,
            error_code="io_error",
            error_message=f"Unable to read '{dir_label}': {exc}",
        )

    _walk(resolved, 0)

    return GgufScanResult(
        configured_directory=configured,
        resolved_directory=dir_label,
        directory_exists=True,
        accessible=True,
        models=models,
        warnings=warnings,
    )
