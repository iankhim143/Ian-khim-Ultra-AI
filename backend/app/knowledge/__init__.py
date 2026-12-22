"""Local Roblox Knowledge Engine backed by SQLite FTS5 BM25 retrieval."""

from app.knowledge.chunker import DocumentChunk, ParsedDocument, chunk_markdown, parse_frontmatter
from app.knowledge.query import build_fts5_query, extract_query_terms
from app.knowledge.service import (
    IndexResult,
    KnowledgeCitation,
    KnowledgeDocumentDetail,
    KnowledgeDocumentSummary,
    KnowledgeSearchHit,
    KnowledgeSearchResponse,
    KnowledgeService,
    KnowledgeStats,
    RagContext,
)

__all__ = [
    "DocumentChunk",
    "IndexResult",
    "KnowledgeCitation",
    "KnowledgeDocumentDetail",
    "KnowledgeDocumentSummary",
    "KnowledgeSearchHit",
    "KnowledgeSearchResponse",
    "KnowledgeService",
    "KnowledgeStats",
    "ParsedDocument",
    "RagContext",
    "build_fts5_query",
    "chunk_markdown",
    "extract_query_terms",
    "parse_frontmatter",
]
