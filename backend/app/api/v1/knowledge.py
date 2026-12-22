"""REST endpoints for the local Roblox Knowledge Engine (SQLite FTS5 RAG)."""

from fastapi import APIRouter, Depends, Query

from app.core.config import Settings, get_settings
from app.db.connection import DatabaseManager
from app.db.dependencies import get_db
from app.knowledge.service import KnowledgeService
from app.schemas.knowledge import (
    KnowledgeChunkResponse,
    KnowledgeDocumentDetailResponse,
    KnowledgeDocumentSummaryResponse,
    KnowledgeReindexRequest,
    KnowledgeReindexResponse,
    KnowledgeSearchHitResponse,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    KnowledgeStatsResponse,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def get_knowledge_service(
    settings: Settings = Depends(get_settings),
    db: DatabaseManager = Depends(get_db),
) -> KnowledgeService:
    """FastAPI dependency returning a KnowledgeService backed by SQLite FTS5."""
    return KnowledgeService(db=db, knowledge_dir=settings.knowledge_dir)


@router.get("/stats", response_model=KnowledgeStatsResponse)
def get_knowledge_stats(
    svc: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeStatsResponse:
    stats = svc.get_stats()
    return KnowledgeStatsResponse(
        total_documents=stats.total_documents,
        total_chunks=stats.total_chunks,
        domains=stats.domains,
        fts5_ready=stats.fts5_ready,
        last_updated_at=stats.last_updated_at,
    )


@router.get("/documents", response_model=list[KnowledgeDocumentSummaryResponse])
def list_knowledge_documents(
    domain: str | None = Query(default=None, max_length=64),
    svc: KnowledgeService = Depends(get_knowledge_service),
) -> list[KnowledgeDocumentSummaryResponse]:
    docs = svc.list_documents(domain=domain)
    return [
        KnowledgeDocumentSummaryResponse(
            id=d.id,
            source_path=d.source_path,
            title=d.title,
            domain=d.domain,
            tags=d.tags,
            summary=d.summary,
            chunk_count=d.chunk_count,
            updated_at=d.updated_at,
        )
        for d in docs
    ]


@router.get("/documents/{doc_id}", response_model=KnowledgeDocumentDetailResponse)
def get_knowledge_document(
    doc_id: str,
    svc: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeDocumentDetailResponse:
    doc = svc.get_document(doc_id)
    return KnowledgeDocumentDetailResponse(
        id=doc.id,
        source_path=doc.source_path,
        title=doc.title,
        domain=doc.domain,
        tags=doc.tags,
        summary=doc.summary,
        chunk_count=doc.chunk_count,
        updated_at=doc.updated_at,
        chunks=[
            KnowledgeChunkResponse(
                id=c.id,
                chunk_index=c.chunk_index,
                heading=c.heading,
                content=c.content,
                token_estimate=c.token_estimate,
            )
            for c in doc.chunks
        ],
    )


@router.post("/search", response_model=KnowledgeSearchResponse)
def search_knowledge(
    payload: KnowledgeSearchRequest,
    svc: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeSearchResponse:
    res = svc.search(payload.query, domain=payload.domain, limit=payload.limit)
    return KnowledgeSearchResponse(
        query=res.query,
        fts_query=res.fts_query,
        domain=res.domain,
        latency_ms=res.latency_ms,
        hits=[
            KnowledgeSearchHitResponse(
                citation_id=h.citation_id,
                doc_id=h.doc_id,
                chunk_id=h.chunk_id,
                title=h.title,
                domain=h.domain,
                heading=h.heading,
                source_path=h.source_path,
                snippet=h.snippet,
                content=h.content,
                score=h.score,
                matched_terms=h.matched_terms,
            )
            for h in res.hits
        ],
    )


@router.post("/reindex", response_model=KnowledgeReindexResponse)
def reindex_knowledge(
    payload: KnowledgeReindexRequest | None = None,
    svc: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeReindexResponse:
    force = bool(payload.force) if payload is not None else False
    result = svc.index_directory(force=force)
    return KnowledgeReindexResponse(
        indexed=result.indexed,
        updated=result.updated,
        skipped=result.skipped,
        removed=result.removed,
        total_documents=result.total_documents,
        total_chunks=result.total_chunks,
        duration_ms=result.duration_ms,
    )
