"""SQLite CRUD operations for persistent non-secret platform settings."""

from app.core.exceptions import NotFoundError
from app.core.validators import validate_setting_key, validate_setting_value
from app.db.connection import DatabaseManager
from app.services.common import utc_now_iso


class SettingsService:
    """Service layer for key-value user preferences stored in SQLite."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_all(self) -> dict[str, str]:
        with self.db.session() as conn:
            rows = conn.execute("SELECT key, value FROM settings ORDER BY key ASC").fetchall()
            return {row["key"]: row["value"] for row in rows}

    def upsert_many(self, updates: dict[str, str]) -> dict[str, str]:
        validated: dict[str, str] = {}
        for k, v in updates.items():
            safe_key = validate_setting_key(k)
            validated[safe_key] = validate_setting_value(safe_key, v)
        now = utc_now_iso()
        with self.db.session() as conn:
            for key, value in validated.items():
                conn.execute(
                    """
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (key, value, now),
                )
            rows = conn.execute("SELECT key, value FROM settings ORDER BY key ASC").fetchall()
            return {row["key"]: row["value"] for row in rows}

    def delete_key(self, key: str) -> None:
        safe_key = validate_setting_key(key)
        with self.db.session() as conn:
            cur = conn.execute("DELETE FROM settings WHERE key = ?", (safe_key,))
            if cur.rowcount == 0:
                raise NotFoundError(f"Setting '{safe_key}' was not found.", code="setting_not_found")
