"""Shared pytest fixtures for IANKHIM ULTRA backend tests."""

from pathlib import Path
from typing import Iterator

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    """Yield an isolated TestClient backed by a temporary SQLite database."""
    settings = Settings(
        _env_file=None,
        environment="test",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=tmp_path / "knowledge",
        exports_dir=tmp_path / "exports",
        models_dir=tmp_path / "data" / "models",
        logs_dir=tmp_path / "data" / "logs",
        server_access_token="test-token-value",
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client
