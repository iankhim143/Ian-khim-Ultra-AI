"""API tests for foundation health and runtime info endpoints."""

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient) -> None:
    """Health endpoint returns expected branding and Phase 3 status."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app_name"] == "IANKHIM ULTRA"
    assert payload["tagline"] == "Your Roblox Development Intelligence"
    assert payload["phase"] == "phase-10-studio-integration"


def test_system_info_masks_secrets_and_reports_db_ready(client: TestClient) -> None:
    """System info reports sanitized metadata and live SQLite readiness."""
    response = client.get("/api/v1/system/info")

    assert response.status_code == 200
    payload = response.json()
    assert payload["server_token_configured"] is True
    assert payload["database_ready"] is True
    assert "server_access_token" not in payload
    assert "test-token-value" not in response.text


def test_not_found_uses_unified_error_envelope(client: TestClient) -> None:
    """Unknown routes return consistent error JSON."""
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    payload = response.json()
    assert payload["error"]["code"] == "http_404"
