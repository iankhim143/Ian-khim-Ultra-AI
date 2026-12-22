"""Unit, API, and RAG integration tests for the Phase 5 SQLite FTS5 Knowledge Engine."""

from collections.abc import AsyncIterator
from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.base import InferenceProvider
from app.ai.service import InferenceService
from app.ai.types import (
    ChatMessage,
    InferenceOptions,
    InferenceResponse,
    ModelInfo,
    ProviderStatus,
    StreamChunk,
)
from app.api.v1.inference import get_inference_service
from app.core.config import Settings
from app.db.connection import DatabaseManager
from app.knowledge.chunker import chunk_markdown, parse_frontmatter
from app.knowledge.query import build_fts5_query
from app.knowledge.service import KnowledgeService
from app.main import create_app

REAL_KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


class _CapturingProvider(InferenceProvider):
    """Test double that records the assembled messages sent by InferenceService."""

    def __init__(self) -> None:
        self.last_messages: list[ChatMessage] = []

    @property
    def name(self) -> str:
        return "ollama"

    async def health_check(self, configured_model: str) -> ProviderStatus:
        return ProviderStatus(
            provider="ollama",
            available=True,
            base_url="http://127.0.0.1:11434",
            configured_model=configured_model,
            model_available=True,
        )

    async def list_models(self) -> list[ModelInfo]:
        return [ModelInfo(name="qwen2.5-coder:1.5b", provider="ollama")]

    async def generate(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> InferenceResponse:
        self.last_messages = list(messages)
        return InferenceResponse(
            content="Use UpdateAsync inside pcall [KB-1].",
            model=options.model,
            provider="ollama",
            done_reason="stop",
            prompt_tokens=40,
            completion_tokens=10,
            duration_ms=5.0,
        )

    async def stream(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> AsyncIterator[StreamChunk]:
        self.last_messages = list(messages)
        yield StreamChunk(delta="Grounded reply [KB-1].", model=options.model, provider="ollama")
        yield StreamChunk(
            done=True,
            model=options.model,
            provider="ollama",
            done_reason="stop",
            completion_tokens=5,
        )


def test_frontmatter_parser_and_heading_chunker() -> None:
    raw = """---
title: Test Guide
domain: testing
tags: alpha, beta
summary: Short summary
---

# Ignored Title Heading

## Section One
First paragraph.

```luau
--!strict
local x = 1
```

## Section Two
Second paragraph.
"""
    doc = parse_frontmatter(raw, fallback_title="fallback")
    assert doc.title == "Test Guide"
    assert doc.domain == "testing"
    assert doc.tags == ["alpha", "beta"]
    assert doc.summary == "Short summary"

    chunks = chunk_markdown(doc.body, max_chars=200)
    assert len(chunks) == 2
    assert chunks[0].heading == "Section One"
    assert "--!strict" in chunks[0].content
    assert chunks[1].heading == "Section Two"
    assert chunks[0].token_estimate > 0


def test_fts5_query_sanitizer_handles_luau_syntax_and_operators() -> None:
    assert build_fts5_query('how to use --!strict "DataStore:UpdateAsync()" AND NOT *?') == (
        '"strict" OR "datastore" OR "updateasync"'
    )
    assert build_fts5_query("!!! --- ???") == ""
    assert build_fts5_query("AND OR NOT") == ""


def test_real_corpus_indexing_idempotency_and_search_relevance(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "kb.db")
    db.initialize()
    svc = KnowledgeService(db=db, knowledge_dir=REAL_KNOWLEDGE_DIR)

    first = svc.index_directory()
    assert first.total_documents == 11
    assert first.indexed == 11
    assert first.updated == 0
    assert first.total_chunks >= 20

    # Re-running without changes skips every document.
    second = svc.index_directory()
    assert second.indexed == 0
    assert second.updated == 0
    assert second.skipped == 11
    assert second.removed == 0

    # Force reindex rebuilds cleanly.
    forced = svc.index_directory(force=True)
    assert forced.updated == 11
    assert forced.total_documents == 11

    # Verify targeted Roblox domain retrieval.
    ds = svc.search("DataStore UpdateAsync BindToClose retry", limit=3)
    assert ds.hits
    assert ds.hits[0].domain == "datastore"
    assert ds.hits[0].citation_id == "KB-1"

    sec = svc.search("RemoteEvent InvokeClient cooldown exploit", domain="remotes", limit=3)
    assert sec.hits
    assert all(h.domain == "remotes" for h in sec.hits)

    path = svc.search("PathfindingService ComputeAsync blocked waypoint", limit=3)
    assert path.hits
    assert path.hits[0].domain == "npcs"


def test_incremental_update_and_orphan_removal(tmp_path: Path) -> None:
    kb_dir = tmp_path / "knowledge"
    kb_dir.mkdir()
    (kb_dir / "README.md").write_text("# Should be skipped\n", encoding="utf-8")
    doc_file = kb_dir / "sample.md"
    doc_file.write_text(
        "---\ntitle: Sample\ndomain: luau\ntags: alpha\n---\n\n## Intro\nHello Roblox alpha.\n",
        encoding="utf-8",
    )

    db = DatabaseManager(tmp_path / "kb.db")
    db.initialize()
    svc = KnowledgeService(db=db, knowledge_dir=kb_dir)

    res1 = svc.index_directory()
    assert res1.indexed == 1
    assert res1.total_documents == 1  # README.md skipped

    doc_file.write_text(
        "---\ntitle: Sample\ndomain: luau\ntags: beta\n---\n\n## Intro\nHello Roblox beta.\n",
        encoding="utf-8",
    )
    res2 = svc.index_directory()
    assert res2.updated == 1
    assert not svc.search("alpha").hits
    assert svc.search("beta").hits

    doc_file.unlink()
    res3 = svc.index_directory()
    assert res3.removed == 1
    assert res3.total_documents == 0
    assert not svc.search("beta").hits


def test_knowledge_rest_api_endpoints(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        environment="test",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=REAL_KNOWLEDGE_DIR,
        exports_dir=tmp_path / "exports",
        models_dir=tmp_path / "data" / "models",
        logs_dir=tmp_path / "data" / "logs",
    )
    with TestClient(create_app(settings)) as client:
        stats = client.get("/api/v1/knowledge/stats")
        assert stats.status_code == 200
        stats_json = stats.json()
        assert stats_json["fts5_ready"] is True
        assert stats_json["total_documents"] == 11
        assert "datastore" in stats_json["domains"]

        docs = client.get("/api/v1/knowledge/documents?domain=luau")
        assert docs.status_code == 200
        doc_list = docs.json()
        assert len(doc_list) == 1
        doc_id = doc_list[0]["id"]

        detail = client.get(f"/api/v1/knowledge/documents/{doc_id}")
        assert detail.status_code == 200
        assert len(detail.json()["chunks"]) >= 1

        missing = client.get("/api/v1/knowledge/documents/does-not-exist")
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "knowledge_doc_not_found"

        search = client.post(
            "/api/v1/knowledge/search",
            json={"query": "TweenService ResetOnSpawn Scale", "limit": 3},
        )
        assert search.status_code == 200
        hits = search.json()["hits"]
        assert hits
        assert hits[0]["domain"] == "ui"

        reindex = client.post("/api/v1/knowledge/reindex", json={"force": False})
        assert reindex.status_code == 200
        assert reindex.json()["skipped"] == 11


def test_rag_grounding_injected_into_generate_and_sse_stream(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        environment="test",
        hardware_profile="low_ram_cpu",
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        knowledge_dir=REAL_KNOWLEDGE_DIR,
        exports_dir=tmp_path / "exports",
        models_dir=tmp_path / "data" / "models",
        logs_dir=tmp_path / "data" / "logs",
    )
    app = create_app(settings)
    capture = _CapturingProvider()

    with TestClient(app) as client:
        db = app.state.db
        app.dependency_overrides[get_inference_service] = lambda: InferenceService(
            settings=settings,
            db=db,
            provider_factory=lambda *_: capture,
        )

        # RAG enabled (default)
        gen = client.post(
            "/api/v1/inference/generate",
            json={
                "mode": "coder",
                "prompt": "How do I retry DataStore UpdateAsync safely?",
                "use_rag": True,
                "rag_top_k": 2,
            },
        )
        assert gen.status_code == 200
        body = gen.json()
        assert body["citations"]
        assert body["citations"][0]["domain"] == "datastore"
        sys_msg = capture.last_messages[0].content
        assert "Local Roblox Knowledge Base References" in sys_msg
        assert "[KB-1]" in sys_msg
        # low_ram_cpu budget keeps both RAG block and full orchestrated system prompt compact (~<650 tok).
        rag_part = sys_msg.split("Local Roblox Knowledge Base References", 1)[1]
        assert len(rag_part) < 1350
        assert len(sys_msg) < 2600

        # RAG explicitly disabled
        gen_no_rag = client.post(
            "/api/v1/inference/generate",
            json={
                "mode": "coder",
                "prompt": "How do I retry DataStore UpdateAsync safely?",
                "use_rag": False,
            },
        )
        assert gen_no_rag.status_code == 200
        assert gen_no_rag.json()["citations"] == []
        assert "Local Roblox Knowledge Base References" not in capture.last_messages[0].content

        # Streaming endpoint emits citations in meta event
        stream = client.post(
            "/api/v1/inference/stream",
            json={
                "mode": "auditor",
                "prompt": "Audit RemoteEvent exploit cooldown validation",
                "use_rag": True,
            },
        )
        assert stream.status_code == 200
        assert "event: meta" in stream.text
        assert '"citations":' in stream.text
        assert "KB-1" in stream.text
        assert "event: token" in stream.text
        assert "event: done" in stream.text
