"""SQLite connection manager with persistent WAL mode, foreign keys, and atomic migrations."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

from app.db.migrations import MIGRATIONS


def split_sql_statements(sql_script: str) -> list[str]:
    """Split a migration script into individual SQL statements safely."""
    statements: list[str] = []
    buffer: list[str] = []
    in_single_quote = False
    in_double_quote = False
    i = 0
    length = len(sql_script)

    while i < length:
        ch = sql_script[i]
        # Skip -- line comments outside quotes.
        if not in_single_quote and not in_double_quote and ch == "-" and i + 1 < length and sql_script[i + 1] == "-":
            while i < length and sql_script[i] != "\n":
                i += 1
            continue

        if ch == "'" and not in_double_quote:
            in_single_quote = not in_single_quote
        elif ch == '"' and not in_single_quote:
            in_double_quote = not in_double_quote

        if ch == ";" and not in_single_quote and not in_double_quote:
            stmt = "".join(buffer).strip()
            if stmt:
                statements.append(stmt)
            buffer.clear()
        else:
            buffer.append(ch)
        i += 1

    tail = "".join(buffer).strip()
    if tail:
        statements.append(tail)
    return statements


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
        """Create a configured SQLite connection without re-writing WAL mode on each request."""
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(
            str(self.database_path),
            check_same_thread=False,
            timeout=5.0,
            isolation_level=None,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        """Yield a transactional SQLite connection and commit or rollback atomically."""
        conn = self.connect()
        conn.execute("BEGIN")
        try:
            yield conn
            conn.execute("COMMIT")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Configure persistent WAL mode once and apply pending migrations atomically."""
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        bootstrap = self.connect()
        try:
            # WAL mode is persisted in the SQLite database header once set.
            bootstrap.execute("PRAGMA journal_mode = WAL;")
            bootstrap.execute(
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
                for row in bootstrap.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for migration in MIGRATIONS:
                if migration.version in applied:
                    continue
                statements = split_sql_statements(migration.sql)
                bootstrap.execute("BEGIN IMMEDIATE")
                try:
                    for stmt in statements:
                        bootstrap.execute(stmt)
                    bootstrap.execute(
                        "INSERT INTO schema_migrations (version, name) VALUES (?, ?)",
                        (migration.version, migration.name),
                    )
                    bootstrap.execute("COMMIT")
                except Exception:
                    if bootstrap.in_transaction:
                        bootstrap.execute("ROLLBACK")
                    raise
        finally:
            bootstrap.close()
        self._initialized = True
