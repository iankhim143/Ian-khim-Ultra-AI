"""Optional server-mode access token middleware using constant-time comparison."""

import hmac
import logging

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import Settings

logger = logging.getLogger("iankhim_ultra.security")

_PUBLIC_PATHS = frozenset({"/api/v1/health", "/docs", "/redoc", "/openapi.json"})


def extract_access_token(request: Request) -> str | None:
    """Extract bearer token or X-Access-Token header from an incoming request."""
    auth_header = request.headers.get("authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        candidate = auth_header[7:].strip()
        if candidate:
            return candidate
    x_token = request.headers.get("x-access-token", "").strip()
    return x_token or None


class ServerAccessTokenMiddleware(BaseHTTPMiddleware):
    """Enforce SERVER_ACCESS_TOKEN on /api/v1/* routes in server deployment mode."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self._settings = settings

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if self._settings.deployment_mode != "server":
            return await call_next(request)

        expected = self._settings.server_access_token.strip()
        if not expected:
            return await call_next(request)

        path = request.url.path
        if (
            request.method == "OPTIONS"
            or path in _PUBLIC_PATHS
            or not path.startswith("/api/v1/")
        ):
            return await call_next(request)

        provided = extract_access_token(request)
        if not provided or not hmac.compare_digest(provided, expected):
            logger.warning("Rejected unauthorized API request to %s %s", request.method, path)
            return JSONResponse(
                status_code=401,
                content={
                    "error": {
                        "code": "unauthorized",
                        "message": "Valid server access token required.",
                    }
                },
                headers={"WWW-Authenticate": "Bearer"},
            )

        return await call_next(request)
