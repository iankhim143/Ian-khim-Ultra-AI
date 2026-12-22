"""Database initialization, WAL pragma, and migration idempotency tests."""

from pathlib import Path

from app.db.connection import DatabaseManager


def test_database_initializes_with_wal_and_foreign_keys(tmp_path: Path) -> None:
    db_path = tmp_path / "db" / "iankhim.db"
    db = DatabaseManager(db_path)
    db.initialize()
    # Second initialize call must remain idempotent.
    db.initialize()

    assert db.is_ready is True

    with db.session() as conn:
        journal = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        migrations = conn.execute("SELECT version, name FROM schema_migrations").fetchall()
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

    assert str(journal).lower() == "wal"
    assert fk == 1
    assert len(migrations) == 2
    assert migrations[0]["name"] == "001_initial_schema"
    assert migrations[1]["name"] == "002_knowledge_fts5"
    assert {
        "projects",
        "project_files",
        "project_memories",
        "conversations",
        "messages",
        "settings",
        "knowledge_documents",
        "knowledge_chunks",
        "knowledge_chunks_fts",
    }.issubset(tables)
