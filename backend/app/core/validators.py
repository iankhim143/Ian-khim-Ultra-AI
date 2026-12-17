"""Domain validation helpers including path-traversal and secret-key checks."""

import re

from app.core.exceptions import ValidationDomainError

_VALID_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._ -]+$")
_VALID_SETTING_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_FORBIDDEN_SETTING_FRAGMENTS = ("secret", "token", "password", "api_key", "private_key")


def normalize_virtual_file_path(raw_path: str) -> str:
    """Validate and normalize a virtual Roblox project file path.

    Rejects empty paths, leading slashes, Windows drive letters, backslashes,
    null bytes, and parent-directory traversal (`..`).
    """
    if "\x00" in raw_path:
        raise ValidationDomainError("File path contains invalid null byte.")

    trimmed = raw_path.strip()
    if not trimmed:
        raise ValidationDomainError("File path cannot be empty.")

    if "\\" in trimmed:
        raise ValidationDomainError("Use forward slashes '/' in virtual Roblox file paths.")

    if trimmed.startswith("/") or re.match(r"^[A-Za-z]:", trimmed):
        raise ValidationDomainError("Absolute paths and drive prefixes are not allowed.")

    segments = trimmed.split("/")
    cleaned: list[str] = []
    for segment in segments:
        if not segment or segment in (".", ".."):
            raise ValidationDomainError(f"Invalid path segment in '{raw_path}'.")
        if not _VALID_SEGMENT_RE.match(segment):
            raise ValidationDomainError(f"Unsupported characters in path segment '{segment}'.")
        cleaned.append(segment)

    return "/".join(cleaned)


def validate_setting_key(key: str) -> str:
    """Ensure setting keys are safe identifiers and never store raw secret keys."""
    normalized = key.strip()
    if not _VALID_SETTING_KEY_RE.match(normalized):
        raise ValidationDomainError(
            "Setting key must match ^[a-z][a-z0-9_]{1,63}$."
        )
    if any(fragment in normalized for fragment in _FORBIDDEN_SETTING_FRAGMENTS):
        raise ValidationDomainError(
            f"Setting key '{normalized}' is disallowed; secrets must stay in server environment variables."
        )
    return normalized
