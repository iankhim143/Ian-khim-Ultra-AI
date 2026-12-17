"""SQLite connection manager with WAL mode, foreign keys, and startup migrations."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

from app.db.migrations import MIGRATIONS


class DatabaseManager:
    """Manages SQLite database initialization and scoped connections."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self._initialized = False

    @property
    def is_ready(self) -> bool:
        """Return whether startup initialization and migrations completed."""
        return self._initialized and self.database_path.exists()

    def connect(self) -> sqlite3.Connection:
        """Create a configured SQLite connection."""
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(
            str(self.database_path),
            check_same_thread=False,
            timeout=5.0,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        """Yield a transactional SQLite connection and commit or rollback cleanly."""
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Apply any pending schema migrations."""
        with self.session() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
                );
                """
            )
            applied = {
                row["version"]
                for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for migration in MIGRATIONS:
                if migration.version in applied:
                    continue
                conn.executescript(migration.sql)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (?, ?)",
                    (migration.version, migration.name),
                )
        self._initialized = True
