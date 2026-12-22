"""Comprehensive unit and API tests for Phase 9 Model Management."""

import json
from pathlib import Path
from typing import Iterator

from fastapi.testclient import TestClient
import httpx
import pytest

from app.ai.advisor import (
    DetectedHardware,
    detect_hardware,
    estimate_model_compatibility,
    get_conservative_recommendations,
)
from app.ai.gguf_manager import scan_gguf_directory, validate_gguf_directory_input
from app.ai.providers.ollama import OllamaProvider
from app.ai.service import InferenceService
from app.api.v1.inference import get_inference_service
from app.core.config import Settings
from app.db.connection import DatabaseManager
from app.main import create_app


def _make_async_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_gguf_directory_scan_valid_empty_invalid_and_traversal(tmp_path: Path) -> None:
    models_dir = tmp_path / "models"
    models_dir.mkdir()

    # Empty folder is handled cleanly
    empty_res = scan_gguf_directory(models_dir, default_dir=models_dir, workspace_root=tmp_path)
    assert empty_res.directory_exists is True
    assert empty_res.accessible is True
    assert empty_res.models == []
    assert empty_res.error_code is None

    # Create sample fake GGUF files + non-GGUF file + nested subfolder
    (models_dir / "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf").write_bytes(b"GGUF" + b"\x00" * 100)
    sub = models_dir / "archive"
    sub.mkdir()
    (sub / "deepseek-coder-7b-Q5_K_M.gguf").write_bytes(b"GGUF" + b"\x00" * 200)
    (models_dir / "notes.txt").write_text("ignore me", encoding="utf-8")

    res = scan_gguf_directory(models_dir, default_dir=models_dir, workspace_root=tmp_path)
    assert res.accessible is True
    assert len(res.models) == 2
    names = {m.filename for m in res.models}
    assert "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf" in names
    assert "deepseek-coder-7b-Q5_K_M.gguf" in names
    qwen = next(m for m in res.models if "qwen" in m.filename)
    assert qwen.parameter_hint == "1.5B"
    assert qwen.quantization_hint == "Q4_K_M"
    assert qwen.accessible is True

    # Missing directory handled gracefully
    missing = scan_gguf_directory(
        tmp_path / "does_not_exist", default_dir=models_dir, workspace_root=tmp_path
    )
    assert missing.directory_exists is False
    assert missing.accessible is False
    assert missing.error_code == "directory_not_found"

    # File instead of directory handled gracefully
    file_path = models_dir / "notes.txt"
    not_dir = scan_gguf_directory(file_path, default_dir=models_dir, workspace_root=tmp_path)
    assert not_dir.accessible is False
    assert not_dir.error_code == "not_a_directory"

    # Traversal rejected
    traversal = scan_gguf_directory("../outside", default_dir=models_dir, workspace_root=tmp_path)
    assert traversal.accessible is False
    assert traversal.error_code == "invalid_directory"
    with pytest.raises(ValueError):
        validate_gguf_directory_input("C:\\Models\\..\\Secrets")


def test_hardware_detection_and_compatibility_advisor() -> None:
    # Live detection never crashes and populates expected structure
    live_hw = detect_hardware()
    assert live_hw.cpu_name
    assert live_hw.os_name

    # User's i3-2100 / 12 GB / GTX 660 2 GB baseline
    i3_hw = DetectedHardware(
        cpu_name="Intel(R) Core(TM) i3-2100 CPU @ 3.10GHz",
        cpu_architecture="AMD64",
        logical_cores=4,
        physical_cores=2,
        ram_total_gb=12.0,
        ram_available_gb=8.5,
        gpu_name="NVIDIA GeForce GTX 660",
        gpu_vram_gb=2.0,
        os_name="Windows 10",
    )
    recs = get_conservative_recommendations(i3_hw)
    rec_names = {r.name for r in recs}
    assert "qwen2.5-coder:1.5b" in rec_names
    assert "qwen2.5-coder:3b" in rec_names
    # Never recommend 14B on 12 GB i3-2100!
    assert "qwen2.5-coder:14b" not in rec_names

    small_est = estimate_model_compatibility(
        model_name="qwen2.5-coder:1.5b",
        context_length=2048,
        hardware=i3_hw,
    )
    assert small_est.verdict == "recommended"
    assert small_est.recommended_gpu_layers == 0  # GTX 660 2 GB -> CPU-only

    large_est = estimate_model_compatibility(
        model_name="qwen2.5-coder:14b",
        context_length=8192,
        hardware=i3_hw,
    )
    assert large_est.verdict == "too_large"
    assert large_est.disclaimer

    # Future upgrade simulation (32 GB RAM / 12 GB VRAM) unlocks larger models
    upgraded_est = estimate_model_compatibility(
        model_name="qwen2.5-coder:7b",
        context_length=8192,
        hardware=i3_hw,
        override_ram_total_gb=32.0,
        override_vram_gb=12.0,
    )
    assert upgraded_est.verdict == "recommended"
    assert upgraded_est.recommended_gpu_layers == 99


def _build_models_app(tmp_path: Path, mock_handler) -> tuple[TestClient, Settings]:
    models_dir = tmp_path / "data" / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    settings = Settings(
        _env_file=None,
        environment="test",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=tmp_path / "knowledge",
        exports_dir=tmp_path / "exports",
        models_dir=models_dir,
        logs_dir=tmp_path / "data" / "logs",
    )
    app = create_app(settings)
    tc = TestClient(app)
    tc.__enter__()
    db: DatabaseManager = app.state.db
    mock_provider = OllamaProvider(http_client=_make_async_client(mock_handler))
    app.dependency_overrides[get_inference_service] = lambda: InferenceService(
        settings=settings,
        db=db,
        provider_factory=lambda *_: mock_provider,
    )
    return tc, settings


def test_models_api_ollama_online_gguf_preferred_and_per_mode_overrides(tmp_path: Path) -> None:
    captured_models: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": "qwen2.5-coder:1.5b",
                            "size": 950_000_000,
                            "details": {"parameter_size": "1.5B", "quantization_level": "Q4_K_M"},
                        },
                        {
                            "name": "qwen2.5-coder:3b",
                            "size": 1_900_000_000,
                            "details": {"parameter_size": "3B", "quantization_level": "Q4_K_M"},
                        },
                    ]
                },
            )
        if request.url.path == "/api/chat":
            body = json.loads(request.content.decode("utf-8"))
            captured_models.append(body["model"])
            return httpx.Response(
                200,
                json={
                    "model": body["model"],
                    "message": {"role": "assistant", "content": "--!strict\nreturn {}"},
                    "done_reason": "stop",
                },
            )
        return httpx.Response(404)

    tc, settings = _build_models_app(tmp_path, handler)
    try:
        # Place a fake GGUF file in a custom user directory
        custom_dir = tmp_path / "my_gguf"
        custom_dir.mkdir()
        (custom_dir / "tiny-coder-1.5b-Q4_K_M.gguf").write_bytes(b"GGUF" + b"\x00" * 64)

        # Scan & save directory
        scan_res = tc.post(
            "/api/v1/models/gguf/scan",
            json={"directory": str(custom_dir), "save_directory": True},
        )
        assert scan_res.status_code == 200
        scan = scan_res.json()
        assert scan["accessible"] is True
        assert len(scan["models"]) == 1
        assert scan["models"][0]["filename"] == "tiny-coder-1.5b-Q4_K_M.gguf"

        # Set preferred GGUF model (and reject traversal filenames)
        bad_pref = tc.put("/api/v1/models/gguf/preferred", json={"filename": "../evil.gguf"})
        assert bad_pref.status_code == 400
        ok_pref = tc.put(
            "/api/v1/models/gguf/preferred",
            json={"filename": "tiny-coder-1.5b-Q4_K_M.gguf"},
        )
        assert ok_pref.status_code == 200
        assert ok_pref.json()["available_in_directory"] is True

        # Ollama test online
        ollama_res = tc.post("/api/v1/models/ollama/test", json={})
        assert ollama_res.status_code == 200
        assert ollama_res.json()["available"] is True
        assert len(ollama_res.json()["models"]) == 2

        # Per-mode overrides (valid installed + invalid missing model flagged honestly)
        put_modes = tc.put(
            "/api/v1/models/modes",
            json={
                "overrides": [
                    {"mode_id": "coder", "provider": "ollama", "model": "qwen2.5-coder:1.5b"},
                    {"mode_id": "architect", "provider": "ollama", "model": "missing:99b"},
                ]
            },
        )
        assert put_modes.status_code == 200
        modes_map = {m["mode_id"]: m for m in put_modes.json()["modes"]}
        assert modes_map["coder"]["effective_model"] == "qwen2.5-coder:1.5b"
        assert modes_map["coder"]["available"] is True
        assert modes_map["architect"]["effective_model"] == "missing:99b"
        assert modes_map["architect"]["available"] is False

        # Generate in 'coder' mode inherits per-mode override automatically
        gen_res = tc.post(
            "/api/v1/inference/generate",
            json={"mode": "coder", "prompt": "Return empty module"},
        )
        assert gen_res.status_code == 200
        assert captured_models[-1] == "qwen2.5-coder:1.5b"

        # Invalid mode rejected
        bad_mode = tc.delete("/api/v1/models/modes/not_a_mode")
        assert bad_mode.status_code == 400

        # Invalid provider rejected
        bad_prov = tc.put(
            "/api/v1/settings",
            json={"settings": {"mode_model_coder_provider": "openai"}},
        )
        assert bad_prov.status_code == 400

        # Reset single mode and reset all
        reset_one = tc.delete("/api/v1/models/modes/coder")
        assert reset_one.status_code == 200
        reset_map = {m["mode_id"]: m for m in reset_one.json()["modes"]}
        assert reset_map["coder"]["is_custom"] is False

        reset_all = tc.post("/api/v1/models/modes/reset")
        assert reset_all.status_code == 200
        assert all(not m["is_custom"] for m in reset_all.json()["modes"])

        # Overview combines everything cleanly
        overview_res = tc.get("/api/v1/models/overview")
        assert overview_res.status_code == 200
        ov = overview_res.json()
        assert ov["auto_download_enabled"] is False
        assert ov["llamacpp_execution_ready"] is False
        assert len(ov["library"]) == 3  # 2 Ollama + 1 GGUF
        assert ov["gguf"]["preferred_model"] == "tiny-coder-1.5b-Q4_K_M.gguf"
    finally:
        tc.__exit__(None, None, None)
        _ = settings


def test_models_api_ollama_offline_returns_setup_guidance(tmp_path: Path) -> None:
    def refuse_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    tc, _ = _build_models_app(tmp_path, refuse_handler)
    try:
        res = tc.post("/api/v1/models/ollama/test", json={})
        assert res.status_code == 200
        body = res.json()
        assert body["available"] is False
        assert body["error_code"] == "provider_unavailable"
        assert len(body["setup_instructions"]) >= 3

        # Overview stays functional with zero installed models
        ov = tc.get("/api/v1/models/overview")
        assert ov.status_code == 200
        assert ov.json()["ollama"]["available"] is False
        assert ov.json()["library"] == []
    finally:
        tc.__exit__(None, None, None)
