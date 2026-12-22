"""Domain validation helpers including path-traversal, secret-key, and setting checks."""

import re
from urllib.parse import urlparse

from app.core.exceptions import ValidationDomainError

_VALID_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._ -]+$")
_VALID_SETTING_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_FORBIDDEN_SETTING_FRAGMENTS = ("secret", "token", "password", "api_key", "private_key")
_ALLOWED_PROVIDERS = frozenset({"ollama", "llamacpp"})
_ALLOWED_HARDWARE_PROFILES = frozenset(
    {"low_ram_cpu", "legacy_cpu", "modern_cpu", "workstation_high", "custom"}
)
_INT_SETTING_BOUNDS: dict[str, tuple[int, int]] = {
    "inference_threads": (1, 64),
    "inference_context_length": (512, 32768),
    "inference_max_tokens": (64, 8192),
    "inference_gpu_layers": (0, 128),
}
_URL_SETTINGS = frozenset({"ollama_base_url", "llamacpp_base_url"})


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


def validate_setting_value(key: str, raw_value: str) -> str:
    """Validate and normalize values for known and generic non-secret settings."""
    value = str(raw_value).strip()
    if "\x00" in value or any(ord(ch) < 32 and ch not in ("\t",) for ch in value):
        raise ValidationDomainError(f"Setting '{key}' contains invalid control characters.")
    if len(value) > 1000:
        raise ValidationDomainError(f"Setting '{key}' exceeds maximum length of 1000 characters.")

    if key == "inference_provider":
        normalized = value.lower()
        if normalized not in _ALLOWED_PROVIDERS:
            raise ValidationDomainError(
                f"Invalid inference_provider '{value}'. Allowed: ollama, llamacpp."
            )
        return normalized

    if key == "hardware_profile":
        normalized = value.lower()
        if normalized not in _ALLOWED_HARDWARE_PROFILES:
            raise ValidationDomainError(
                f"Invalid hardware_profile '{value}'. "
                f"Allowed: {', '.join(sorted(_ALLOWED_HARDWARE_PROFILES))}."
            )
        return normalized

    if key == "default_model" or key == "preferred_gguf_model" or (
        key.startswith("mode_model_") and key.endswith("_model")
    ):
        if not value or len(value) > 120:
            raise ValidationDomainError(f"{key} must be between 1 and 120 characters.")
        return value

    if key.startswith("mode_model_") and key.endswith("_provider"):
        normalized = value.lower()
        if normalized not in _ALLOWED_PROVIDERS:
            raise ValidationDomainError(
                f"Invalid provider '{value}' for '{key}'. Allowed: ollama, llamacpp."
            )
        return normalized

    if key == "gguf_models_dir":
        if not value or len(value) > 400:
            raise ValidationDomainError("gguf_models_dir must be between 1 and 400 characters.")
        parts = re.split(r"[/\\]+", value)
        if any(part == ".." for part in parts):
            raise ValidationDomainError(
                "Parent directory traversal ('..') is not allowed in gguf_models_dir."
            )
        return value

    if key in _INT_SETTING_BOUNDS:
        lo, hi = _INT_SETTING_BOUNDS[key]
        try:
            parsed = int(value)
        except ValueError as exc:
            raise ValidationDomainError(f"Setting '{key}' must be an integer ({lo}–{hi}).") from exc
        if parsed < lo or parsed > hi:
            raise ValidationDomainError(f"Setting '{key}' must be between {lo} and {hi}.")
        return str(parsed)

    if key in _URL_SETTINGS:
        cleaned = value.rstrip("/")
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValidationDomainError(
                f"Setting '{key}' must be a valid http:// or https:// URL."
            )
        return cleaned

    return value
