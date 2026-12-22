"""Mocked unit and API tests for Phase 4 local AI inference (no model download required)."""

import asyncio
import json
from pathlib import Path
from typing import Iterator

from fastapi.testclient import TestClient
import httpx
import pytest

from app.ai.exceptions import ModelNotFoundError, ProviderTimeoutError, ProviderUnavailableError
from app.ai.hardware import get_hardware_profile
from app.ai.modes import AI_MODE_REGISTRY, get_ai_mode
from app.ai.providers.llamacpp import LlamaCppProvider
from app.ai.providers.ollama import OllamaProvider
from app.ai.service import InferenceService
from app.ai.types import ChatMessage, InferenceOptions
from app.api.v1.inference import get_inference_service
from app.core.config import Settings
from app.db.connection import DatabaseManager
from app.main import create_app


def _make_async_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_hardware_profiles_cpu_first_and_ryzen_upgrade() -> None:
    legacy = get_hardware_profile("legacy_cpu")
    assert legacy.device == "cpu"
    assert legacy.default_gpu_layers == 0
    assert legacy.avx2_assumed is False
    assert legacy.default_context_length == 4096

    low_ram = get_hardware_profile("low_ram_cpu")
    assert low_ram.default_context_length == 2048
    assert low_ram.default_max_tokens == 512

    modern = get_hardware_profile("modern_cpu")
    assert modern.default_context_length == 8192
    assert modern.avx2_assumed is True

    workstation = get_hardware_profile("workstation_high")
    assert workstation.max_context_length == 32768

    fallback = get_hardware_profile("nonexistent")
    assert fallback.id == "legacy_cpu"


def test_all_eight_ai_modes_registered_without_foundation_claim() -> None:
    expected = {
        "builder",
        "coder",
        "debugger",
        "architect",
        "planner",
        "auditor",
        "optimizer",
        "chat",
    }
    assert set(AI_MODE_REGISTRY.keys()) == expected
    for mode in AI_MODE_REGISTRY.values():
        assert "Never claim to be a newly trained foundation model" in mode.system_prompt
        assert "--!strict" in mode.system_prompt
    assert get_ai_mode("unknown").id == "chat"


def test_ollama_provider_health_and_model_matching() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        assert request.method == "GET"
        return httpx.Response(
            200,
            json={
                "models": [
                    {
                        "name": "qwen2.5-coder:1.5b",
                        "size": 986_000_000,
                        "details": {
                            "parameter_size": "1.5B",
                            "quantization_level": "Q4_K_M",
                            "family": "qwen2",
                        },
                    }
                ]
            },
        )

    async def _run() -> None:
        provider = OllamaProvider(http_client=_make_async_client(handler))
        ok = await provider.health_check("qwen2.5-coder:1.5b")
        assert ok.available is True
        assert ok.model_available is True
        assert ok.models[0].parameter_size == "1.5B"
        assert ok.models[0].quantization == "Q4_K_M"

        missing = await provider.health_check("qwen2.5-coder:3b")
        assert missing.available is True
        assert missing.model_available is False
        assert missing.error_code == "model_not_found"
        assert "ollama pull qwen2.5-coder:3b" in (missing.error_message or "")

    asyncio.run(_run())


def test_ollama_provider_unavailable_and_timeout_errors() -> None:
    def refuse_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused")

    def timeout_handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out")

    async def _run() -> None:
        offline = OllamaProvider(http_client=_make_async_client(refuse_handler))
        status = await offline.health_check("qwen2.5-coder:1.5b")
        assert status.available is False
        assert status.error_code == "provider_unavailable"
        with pytest.raises(ProviderUnavailableError):
            await offline.generate([ChatMessage("user", "hi")], InferenceOptions("qwen2.5-coder:1.5b"))

        slow = OllamaProvider(http_client=_make_async_client(timeout_handler))
        status_slow = await slow.health_check("qwen2.5-coder:1.5b")
        assert status_slow.available is False
        assert status_slow.error_code == "provider_timeout"
        with pytest.raises(ProviderTimeoutError):
            await slow.generate([ChatMessage("user", "hi")], InferenceOptions("qwen2.5-coder:1.5b"))

    asyncio.run(_run())


def test_ollama_generate_and_model_not_found() -> None:
    captured_payload: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        # Guarantee auto-pull endpoints are never called.
        assert "pull" not in request.url.path
        nonlocal captured_payload
        captured_payload = json.loads(request.content.decode("utf-8"))
        if captured_payload.get("model") == "missing:model":
            return httpx.Response(404, json={"error": "model 'missing:model' not found"})
        return httpx.Response(
            200,
            json={
                "model": "qwen2.5-coder:1.5b",
                "message": {"role": "assistant", "content": "--!strict\nprint('hello')"},
                "done_reason": "stop",
                "prompt_eval_count": 24,
                "eval_count": 12,
            },
        )

    async def _run() -> None:
        provider = OllamaProvider(http_client=_make_async_client(handler))
        res = await provider.generate(
            [ChatMessage("user", "Write a Luau print")],
            InferenceOptions(
                model="qwen2.5-coder:1.5b",
                context_length=2048,
                threads=4,
                gpu_layers=0,
                max_tokens=256,
            ),
        )
        assert res.content == "--!strict\nprint('hello')"
        assert res.verified is False
        assert res.prompt_tokens == 24
        assert res.completion_tokens == 12
        opts = captured_payload["options"]
        assert isinstance(opts, dict)
        assert opts["num_ctx"] == 2048
        assert opts["num_gpu"] == 0
        assert opts["num_predict"] == 256

        with pytest.raises(ModelNotFoundError):
            await provider.generate(
                [ChatMessage("user", "hi")],
                InferenceOptions(model="missing:model"),
            )

    asyncio.run(_run())


def test_ollama_stream_ndjson_and_llamacpp_stub() -> None:
    ndjson = "\n".join(
        [
            json.dumps({"model": "qwen2.5-coder:1.5b", "message": {"content": "local "}, "done": False}),
            json.dumps({"model": "qwen2.5-coder:1.5b", "message": {"content": "ok"}, "done": True, "done_reason": "stop", "eval_count": 2}),
        ]
    )

    def stream_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=ndjson.encode("utf-8"))

    async def _run() -> None:
        provider = OllamaProvider(http_client=_make_async_client(stream_handler))
        chunks = [
            c
            async for c in provider.stream(
                [ChatMessage("user", "ping")],
                InferenceOptions(model="qwen2.5-coder:1.5b"),
            )
        ]
        assert "".join(c.delta for c in chunks) == "local ok"
        assert chunks[-1].done is True
        assert chunks[-1].completion_tokens == 2

        llama = LlamaCppProvider()
        st = await llama.health_check("test.gguf")
        assert st.available is False
        assert st.error_code == "provider_not_implemented"

    asyncio.run(_run())


@pytest.fixture
def inference_client(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings(
        _env_file=None,
        environment="test",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=tmp_path / "knowledge",
        exports_dir=tmp_path / "exports",
        models_dir=tmp_path / "data" / "models",
        logs_dir=tmp_path / "data" / "logs",
    )
    app = create_app(settings)

    def mock_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "qwen2.5-coder:1.5b", "size": 950_000_000}]},
            )
        if request.url.path == "/api/chat":
            body = json.loads(request.content.decode("utf-8"))
            if body.get("stream"):
                ndjson = "\n".join(
                    [
                        json.dumps({"model": body["model"], "message": {"content": "Hello "}, "done": False}),
                        json.dumps({"model": body["model"], "message": {"content": "Roblox"}, "done": True, "done_reason": "stop"}),
                    ]
                )
                return httpx.Response(200, content=ndjson.encode("utf-8"))
            return httpx.Response(
                200,
                json={
                    "model": body["model"],
                    "message": {"role": "assistant", "content": "Modular Luau reply"},
                    "done_reason": "stop",
                    "prompt_eval_count": 10,
                    "eval_count": 4,
                },
            )
        return httpx.Response(404)

    with TestClient(app) as tc:
        db: DatabaseManager = app.state.db
        mock_provider = OllamaProvider(http_client=_make_async_client(mock_handler))
        app.dependency_overrides[get_inference_service] = lambda: InferenceService(
            settings=settings,
            db=db,
            provider_factory=lambda *_: mock_provider,
        )
        yield tc


def test_inference_api_endpoints_and_sqlite_overrides(inference_client: TestClient) -> None:
    # Check modes & profiles
    modes_res = inference_client.get("/api/v1/inference/modes")
    assert modes_res.status_code == 200
    assert len(modes_res.json()["modes"]) == 8

    prof_res = inference_client.get("/api/v1/inference/profiles")
    assert prof_res.status_code == 200
    assert prof_res.json()["active_profile_id"] == "legacy_cpu"

    # Override profile & model via persistent SQLite settings
    put_res = inference_client.put(
        "/api/v1/settings",
        json={
            "settings": {
                "hardware_profile": "low_ram_cpu",
                "default_model": "qwen2.5-coder:1.5b",
            }
        },
    )
    assert put_res.status_code == 200

    status_res = inference_client.get("/api/v1/inference/status")
    assert status_res.status_code == 200
    st = status_res.json()
    assert st["available"] is True
    assert st["model_available"] is True
    assert st["hardware_profile"]["id"] == "low_ram_cpu"
    assert st["effective_context_length"] == 2048
    assert st["auto_download_enabled"] is False
    assert st["is_foundation_model"] is False

    # Models endpoint
    models_res = inference_client.get("/api/v1/inference/models")
    assert models_res.status_code == 200
    assert models_res.json()["models"][0]["name"] == "qwen2.5-coder:1.5b"

    # Create conversation & test generate persistence
    conv_id = inference_client.post(
        "/api/v1/conversations",
        json={"mode": "coder", "title": "Luau test"},
    ).json()["id"]

    gen_res = inference_client.post(
        "/api/v1/inference/generate",
        json={"mode": "coder", "prompt": "Make a module", "conversation_id": conv_id},
    )
    assert gen_res.status_code == 200
    gen = gen_res.json()
    assert gen["content"] == "Modular Luau reply"
    assert gen["verified"] is False

    conv_detail = inference_client.get(f"/api/v1/conversations/{conv_id}").json()
    assert len(conv_detail["messages"]) == 2
    assert conv_detail["messages"][0]["role"] == "user"
    assert conv_detail["messages"][1]["role"] == "assistant"

    # Test SSE streaming endpoint
    stream_res = inference_client.post(
        "/api/v1/inference/stream",
        json={"mode": "chat", "prompt": "Say hi"},
    )
    assert stream_res.status_code == 200
    assert "text/event-stream" in stream_res.headers["content-type"]
    assert "event: meta" in stream_res.text
    assert "event: token" in stream_res.text
    assert "Hello " in stream_res.text
    assert "Roblox" in stream_res.text
    assert "event: done" in stream_res.text
