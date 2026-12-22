"""Domain exceptions for local AI inference failures."""

from app.core.exceptions import PlatformError


class ProviderUnavailableError(PlatformError):
    """Raised when the configured inference runtime cannot be reached."""

    def __init__(self, message: str, code: str = "provider_unavailable") -> None:
        super().__init__(message=message, code=code, status_code=503)


class ModelNotFoundError(PlatformError):
    """Raised when the requested model is not installed locally."""

    def __init__(self, message: str, code: str = "model_not_found") -> None:
        super().__init__(message=message, code=code, status_code=404)


class ProviderTimeoutError(PlatformError):
    """Raised when local inference exceeds the configured timeout."""

    def __init__(self, message: str, code: str = "provider_timeout") -> None:
        super().__init__(message=message, code=code, status_code=504)


class InferenceError(PlatformError):
    """Raised on malformed or failed responses from an inference runtime."""

    def __init__(self, message: str, code: str = "inference_error") -> None:
        super().__init__(message=message, code=code, status_code=502)
