"""Shared helpers for SQLite persistence services."""

from datetime import datetime, timezone
import sqlite3
from uuid import uuid4

from app.core.exceptions import NotFoundError


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    """Generate a compact string UUID."""
    return str(uuid4())


def ensure_project_exists(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    """Return project row or raise NotFoundError."""
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"Project '{project_id}' was not found.", code="project_not_found")
    return row
