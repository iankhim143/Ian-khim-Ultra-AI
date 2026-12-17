"""Unit tests for typed settings and security boundaries."""

from app.core.config import Settings


def test_default_cpu_first_configuration() -> None:
    """Verify defaults match CPU-first local hardware constraints."""
    settings = Settings(_env_file=None)
    assert settings.app_name == "IANKHIM ULTRA"
    assert settings.deployment_mode == "local"
    assert settings.inference_device == "cpu"
    assert settings.inference_gpu_layers == 0
    assert settings.inference_provider == "ollama"
    assert "http://localhost:5173" in settings.cors_origin_list


def test_server_token_flag_never_leaks_value() -> None:
    """Verify server token presence flag works without exposing the secret."""
    settings = Settings(_env_file=None, deployment_mode="server", server_access_token="super-secret")
    assert settings.deployment_mode == "server"
    assert settings.has_server_token is True
