"""Security, validation, migration atomicity, GGUF discovery, and sync tests."""

import asyncio
from pathlib import Path
import sqlite3

from fastapi.testclient import TestClient
import pytest

from app.ai.providers.llamacpp import LlamaCppProvider, scan_local_gguf_models
from app.core.config import Settings
from app.db.connection import DatabaseManager, split_sql_statements
from app.db.migrations import Migration
from app.main import create_app


def _make_settings(tmp_path: Path, **overrides) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=tmp_path / "knowledge",
        exports_dir=tmp_path / "exports",
        models_dir=tmp_path / "data" / "models",
        logs_dir=tmp_path / "data" / "logs",
        **overrides,
    )


def test_server_mode_enforces_access_token(tmp_path: Path) -> None:
    settings = _make_settings(
        tmp_path,
        deployment_mode="server",
        server_access_token="super-secret-server-token",
    )
    with TestClient(create_app(settings)) as client:
        # Public health check stays accessible
        assert client.get("/api/v1/health").status_code == 200

        # Preflight OPTIONS passes through
        opt_res = client.options(
            "/api/v1/projects",
            headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert opt_res.status_code == 200

        # Missing token rejected on all protected routes
        for route in ("/api/v1/projects", "/api/v1/settings", "/api/v1/system/info", "/api/v1/inference/profiles"):
            res = client.get(route)
            assert res.status_code == 401
            assert res.json()["error"]["code"] == "unauthorized"

        # Wrong token rejected
        wrong = client.get(
            "/api/v1/projects",
            headers={"Authorization": "Bearer wrong-token"},
        )
        assert wrong.status_code == 401

        # Valid Bearer token accepted
        ok_bearer = client.get(
            "/api/v1/projects",
            headers={"Authorization": "Bearer super-secret-server-token"},
        )
        assert ok_bearer.status_code == 200

        # Valid X-Access-Token accepted
        ok_header = client.get(
            "/api/v1/settings",
            headers={"X-Access-Token": "super-secret-server-token"},
        )
        assert ok_header.status_code == 200


def test_local_mode_does_not_require_access_token(tmp_path: Path) -> None:
    settings = _make_settings(
        tmp_path,
        deployment_mode="local",
        server_access_token="ignored-in-local-mode",
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/projects").status_code == 200


@pytest.mark.parametrize(
    "key,bad_value",
    [
        ("inference_provider", "openai"),
        ("hardware_profile", "quantum_rig"),
        ("inference_threads", "0"),
        ("inference_threads", "abc"),
        ("inference_threads", "999"),
        ("inference_context_length", "128"),
        ("inference_max_tokens", "99999"),
        ("inference_gpu_layers", "-1"),
        ("ollama_base_url", "file:///etc/passwd"),
        ("ollama_base_url", "not-a-url"),
        ("default_model", "   "),
        ("default_model", "bad\x00model"),
    ],
)
def test_settings_value_validation_rejects_invalid_values(
    client: TestClient, key: str, bad_value: str
) -> None:
    res = client.put("/api/v1/settings", json={"settings": {key: bad_value}})
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "invalid_input"


def test_system_info_reflects_persisted_sqlite_settings(client: TestClient) -> None:
    put_res = client.put(
        "/api/v1/settings",
        json={
            "settings": {
                "inference_provider": "llamacpp",
                "hardware_profile": "modern_cpu",
                "default_model": "qwen2.5-coder:7b",
                "inference_threads": "8",
                "inference_context_length": "8192",
            }
        },
    )
    assert put_res.status_code == 200

    info = client.get("/api/v1/system/info").json()
    assert info["version"] == "0.10.0"
    assert info["inference_provider"] == "llamacpp"
    assert info["default_model"] == "qwen2.5-coder:7b"
    assert info["inference_threads"] == 8
    assert info["inference_context_length"] == 8192


def test_sql_statement_splitter_and_atomic_migration_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sql = """
    -- Comment with ; semicolon
    CREATE TABLE a (id TEXT PRIMARY KEY, note TEXT DEFAULT 'x;y');
    CREATE TABLE b (id TEXT PRIMARY KEY);
    """
    stmts = split_sql_statements(sql)
    assert len(stmts) == 2
    assert "x;y" in stmts[0]

    broken_migration = Migration(
        version=99,
        name="099_broken",
        sql="""
        CREATE TABLE should_rollback (id TEXT PRIMARY KEY);
        INVALID SQL STATEMENT;
        """,
    )
    import app.db.connection as conn_mod

    monkeypatch.setattr(conn_mod, "MIGRATIONS", conn_mod.MIGRATIONS + (broken_migration,))
    db_path = tmp_path / "rollback.db"
    db = DatabaseManager(db_path)

    with pytest.raises(sqlite3.OperationalError):
        db.initialize()

    # Earlier DDL from the failing migration must be rolled back atomically.
    raw = sqlite3.connect(str(db_path))
    try:
        tables = {
            row[0]
            for row in raw.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        journal = raw.execute("PRAGMA journal_mode;").fetchone()[0]
    finally:
        raw.close()

    assert "should_rollback" not in tables
    assert str(journal).lower() == "wal"


def test_llamacpp_discovers_local_gguf_files_without_loading(tmp_path: Path) -> None:
    models_dir = tmp_path / "models"
    models_dir.mkdir()
    (models_dir / "qwen2.5-coder-1.5b-q4_k_m.gguf").write_bytes(b"fake-gguf")
    (models_dir / "ignore.txt").write_text("not a model", encoding="utf-8")

    found = scan_local_gguf_models(models_dir)
    assert len(found) == 1
    assert found[0].name == "qwen2.5-coder-1.5b-q4_k_m.gguf"
    assert found[0].size_bytes == 9

    async def _check() -> None:
        provider = LlamaCppProvider(models_dir=models_dir)
        status = await provider.health_check("qwen2.5-coder-1.5b-q4_k_m.gguf")
        assert status.available is False
        assert status.model_available is True
        assert status.error_code == "provider_not_implemented"
        assert len(status.models) == 1

    asyncio.run(_check())
