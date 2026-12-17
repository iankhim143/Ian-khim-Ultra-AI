"""FastAPI dependency helpers for database access."""

from fastapi import Request

from app.core.exceptions import PlatformError
from app.db.connection import DatabaseManager


def get_db(request: Request) -> DatabaseManager:
    """Retrieve the initialized DatabaseManager from application state."""
    db = getattr(request.app.state, "db", None)
    if not isinstance(db, DatabaseManager):
        raise PlatformError(
            "Database is not initialized.",
            code="database_unavailable",
            status_code=503,
        )
    return db
