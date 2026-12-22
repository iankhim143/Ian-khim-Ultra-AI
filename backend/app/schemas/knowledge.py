"""Pydantic schemas for the local SQLite FTS5 Roblox Knowledge Engine."""

from pydantic import BaseModel, Field


class KnowledgeStatsResponse(BaseModel):
    total_documents: int
    total_chunks: int
    domains: list[str]
    fts5_ready: bool
    last_updated_at: str | None = None


class KnowledgeDocumentSummaryResponse(BaseModel):
    id: str
    source_path: str
    title: str
    domain: str
    tags: list[str]
    summary: str
    chunk_count: int
    updated_at: str


class KnowledgeChunkResponse(BaseModel):
    id: str
    chunk_index: int
    heading: str
    content: str
    token_estimate: int


class KnowledgeDocumentDetailResponse(KnowledgeDocumentSummaryResponse):
    chunks: list[KnowledgeChunkResponse]


class KnowledgeCitationResponse(BaseModel):
    citation_id: str
    doc_id: str
    chunk_id: str
    title: str
    domain: str
    heading: str
    source_path: str
    score: float


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    domain: str | None = Field(default=None, max_length=64)
    limit: int = Field(default=5, ge=1, le=20)


class KnowledgeSearchHitResponse(BaseModel):
    citation_id: str
    doc_id: str
    chunk_id: str
    title: str
    domain: str
    heading: str
    source_path: str
    snippet: str
    content: str
    score: float
    matched_terms: list[str]


class KnowledgeSearchResponse(BaseModel):
    query: str
    fts_query: str
    domain: str | None = None
    latency_ms: float
    hits: list[KnowledgeSearchHitResponse]


class KnowledgeReindexRequest(BaseModel):
    force: bool = False


class KnowledgeReindexResponse(BaseModel):
    indexed: int
    updated: int
    skipped: int
    removed: int
    total_documents: int
    total_chunks: int
    duration_ms: float
