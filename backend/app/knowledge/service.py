"""SQLite FTS5 Knowledge Base indexing, BM25 search, and RAG context builder."""

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import sqlite3
import time

from app.core.exceptions import NotFoundError, ValidationDomainError
from app.db.connection import DatabaseManager
from app.knowledge.chunker import DocumentChunk, chunk_markdown, parse_frontmatter
from app.knowledge.query import build_fts5_query, extract_query_terms
from app.services.common import new_id, utc_now_iso


@dataclass(frozen=True)
class IndexResult:
    indexed: int
    updated: int
    skipped: int
    removed: int
    total_documents: int
    total_chunks: int
    duration_ms: float


@dataclass(frozen=True)
class KnowledgeStats:
    total_documents: int
    total_chunks: int
    domains: list[str]
    fts5_ready: bool
    last_updated_at: str | None


@dataclass(frozen=True)
class KnowledgeDocumentSummary:
    id: str
    source_path: str
    title: str
    domain: str
    tags: list[str]
    summary: str
    chunk_count: int
    updated_at: str


@dataclass(frozen=True)
class KnowledgeChunkView:
    id: str
    chunk_index: int
    heading: str
    content: str
    token_estimate: int


@dataclass(frozen=True)
class KnowledgeDocumentDetail(KnowledgeDocumentSummary):
    chunks: list[KnowledgeChunkView] = field(default_factory=list)


@dataclass(frozen=True)
class KnowledgeCitation:
    citation_id: str
    doc_id: str
    chunk_id: str
    title: str
    domain: str
    heading: str
    source_path: str
    score: float


@dataclass(frozen=True)
class KnowledgeSearchHit:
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


@dataclass(frozen=True)
class KnowledgeSearchResponse:
    query: str
    fts_query: str
    domain: str | None
    latency_ms: float
    hits: list[KnowledgeSearchHit]


@dataclass(frozen=True)
class RagContext:
    prompt_block: str
    citations: list[KnowledgeCitation]


def _decode_tags(raw: str) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(t) for t in parsed if str(t).strip()]
    except json.JSONDecodeError:
        pass
    return [t.strip() for t in raw.split(",") if t.strip()]


def _normalize_domain_filter(domain: str | None) -> str | None:
    if domain is None:
        return None
    cleaned = domain.strip().lower()
    return cleaned or None


def _row_to_doc_summary(row: sqlite3.Row) -> KnowledgeDocumentSummary:
    return KnowledgeDocumentSummary(
        id=row["id"],
        source_path=row["source_path"],
        title=row["title"],
        domain=row["domain"],
        tags=_decode_tags(row["tags"]),
        summary=row["summary"],
        chunk_count=int(row["chunk_count"]),
        updated_at=row["updated_at"],
    )


class KnowledgeService:
    """Manages local Markdown corpus indexing and FTS5 BM25 retrieval."""

    def __init__(self, db: DatabaseManager, knowledge_dir: Path) -> None:
        self.db = db
        self.knowledge_dir = knowledge_dir

    def _discover_markdown_files(self) -> dict[str, Path]:
        if not self.knowledge_dir.exists():
            return {}
        root_resolved = self.knowledge_dir.resolve()
        discovered: dict[str, Path] = {}
        for path in sorted(root_resolved.rglob("*.md")):
            if not path.is_file():
                continue
            if path.name.lower() == "readme.md":
                continue
            resolved = path.resolve()
            if not resolved.is_relative_to(root_resolved):
                continue
            rel_path = resolved.relative_to(root_resolved).as_posix()
            discovered[rel_path] = resolved
        return discovered

    def _replace_document_chunks(
        self,
        conn: sqlite3.Connection,
        *,
        doc_id: str,
        source_path: str,
        title: str,
        domain: str,
        tags_text: str,
        chunks: list[DocumentChunk],
    ) -> None:
        conn.execute("DELETE FROM knowledge_chunks_fts WHERE doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM knowledge_chunks WHERE doc_id = ?", (doc_id,))

        for chunk in chunks:
            chunk_id = new_id()
            conn.execute(
                """
                INSERT INTO knowledge_chunks (id, doc_id, chunk_index, heading, content, token_estimate)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk_id,
                    doc_id,
                    chunk.chunk_index,
                    chunk.heading,
                    chunk.content,
                    chunk.token_estimate,
                ),
            )
            conn.execute(
                """
                INSERT INTO knowledge_chunks_fts
                    (title, heading, domain, tags, content, chunk_id, doc_id, source_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title,
                    chunk.heading,
                    domain,
                    tags_text,
                    chunk.content,
                    chunk_id,
                    doc_id,
                    source_path,
                ),
            )

    def index_directory(self, *, force: bool = False) -> IndexResult:
        """Scan knowledge_dir and incrementally synchronize SQLite FTS5 tables."""
        started = time.perf_counter()
        files = self._discover_markdown_files()
        indexed = 0
        updated = 0
        skipped = 0
        removed = 0
        now = utc_now_iso()

        with self.db.session() as conn:
            existing_rows = conn.execute(
                "SELECT id, source_path, content_hash FROM knowledge_documents"
            ).fetchall()
            existing = {row["source_path"]: row for row in existing_rows}

            # Remove stale documents whose source file no longer exists on disk.
            for source_path, row in existing.items():
                if source_path not in files:
                    conn.execute(
                        "DELETE FROM knowledge_chunks_fts WHERE doc_id = ?",
                        (row["id"],),
                    )
                    conn.execute(
                        "DELETE FROM knowledge_documents WHERE id = ?",
                        (row["id"],),
                    )
                    removed += 1

            for source_path, full_path in files.items():
                raw_bytes = full_path.read_bytes()
                content_hash = hashlib.sha256(raw_bytes).hexdigest()
                prev = existing.get(source_path)
                if prev is not None and not force and prev["content_hash"] == content_hash:
                    skipped += 1
                    continue

                raw_text = raw_bytes.decode("utf-8", errors="replace")
                parsed = parse_frontmatter(raw_text, fallback_title=full_path.stem)
                chunks = chunk_markdown(parsed.body)
                tags_json = json.dumps(parsed.tags)
                tags_text = " ".join(parsed.tags)

                if prev is None:
                    doc_id = new_id()
                    conn.execute(
                        """
                        INSERT INTO knowledge_documents
                            (id, source_path, title, domain, tags, summary, content_hash, chunk_count, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            doc_id,
                            source_path,
                            parsed.title,
                            parsed.domain,
                            tags_json,
                            parsed.summary,
                            content_hash,
                            len(chunks),
                            now,
                        ),
                    )
                    indexed += 1
                else:
                    doc_id = prev["id"]
                    conn.execute(
                        """
                        UPDATE knowledge_documents
                        SET title = ?, domain = ?, tags = ?, summary = ?,
                            content_hash = ?, chunk_count = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            parsed.title,
                            parsed.domain,
                            tags_json,
                            parsed.summary,
                            content_hash,
                            len(chunks),
                            now,
                            doc_id,
                        ),
                    )
                    updated += 1

                self._replace_document_chunks(
                    conn,
                    doc_id=doc_id,
                    source_path=source_path,
                    title=parsed.title,
                    domain=parsed.domain,
                    tags_text=tags_text,
                    chunks=chunks,
                )

            total_docs = int(
                conn.execute("SELECT COUNT(*) FROM knowledge_documents").fetchone()[0]
            )
            total_chunks = int(
                conn.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0]
            )

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return IndexResult(
            indexed=indexed,
            updated=updated,
            skipped=skipped,
            removed=removed,
            total_documents=total_docs,
            total_chunks=total_chunks,
            duration_ms=elapsed_ms,
        )

    def get_stats(self) -> KnowledgeStats:
        """Return summary statistics about the local FTS5 knowledge index."""
        with self.db.session() as conn:
            doc_row = conn.execute(
                "SELECT COUNT(*) AS cnt, MAX(updated_at) AS last_updated FROM knowledge_documents"
            ).fetchone()
            chunk_cnt = int(
                conn.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0]
            )
            domain_rows = conn.execute(
                "SELECT DISTINCT domain FROM knowledge_documents ORDER BY domain ASC"
            ).fetchall()
            fts_row = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='knowledge_chunks_fts'"
            ).fetchone()

        return KnowledgeStats(
            total_documents=int(doc_row["cnt"]),
            total_chunks=chunk_cnt,
            domains=[row["domain"] for row in domain_rows],
            fts5_ready=fts_row is not None,
            last_updated_at=doc_row["last_updated"],
        )

    def list_documents(self, *, domain: str | None = None) -> list[KnowledgeDocumentSummary]:
        """List indexed Roblox knowledge documents, optionally filtered by domain."""
        norm_domain = _normalize_domain_filter(domain)
        with self.db.session() as conn:
            if norm_domain:
                rows = conn.execute(
                    """
                    SELECT id, source_path, title, domain, tags, summary, chunk_count, updated_at
                    FROM knowledge_documents
                    WHERE domain = ?
                    ORDER BY source_path ASC
                    """,
                    (norm_domain,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, source_path, title, domain, tags, summary, chunk_count, updated_at
                    FROM knowledge_documents
                    ORDER BY source_path ASC
                    """
                ).fetchall()
        return [_row_to_doc_summary(row) for row in rows]

    def get_document(self, doc_id: str) -> KnowledgeDocumentDetail:
        """Return a single indexed document along with its ordered chunks."""
        with self.db.session() as conn:
            doc_row = conn.execute(
                """
                SELECT id, source_path, title, domain, tags, summary, chunk_count, updated_at
                FROM knowledge_documents
                WHERE id = ?
                """,
                (doc_id,),
            ).fetchone()
            if doc_row is None:
                raise NotFoundError(
                    f"Knowledge document '{doc_id}' was not found.",
                    code="knowledge_doc_not_found",
                )
            chunk_rows = conn.execute(
                """
                SELECT id, chunk_index, heading, content, token_estimate
                FROM knowledge_chunks
                WHERE doc_id = ?
                ORDER BY chunk_index ASC
                """,
                (doc_id,),
            ).fetchall()

        summary = _row_to_doc_summary(doc_row)
        return KnowledgeDocumentDetail(
            id=summary.id,
            source_path=summary.source_path,
            title=summary.title,
            domain=summary.domain,
            tags=summary.tags,
            summary=summary.summary,
            chunk_count=summary.chunk_count,
            updated_at=summary.updated_at,
            chunks=[
                KnowledgeChunkView(
                    id=row["id"],
                    chunk_index=int(row["chunk_index"]),
                    heading=row["heading"],
                    content=row["content"],
                    token_estimate=int(row["token_estimate"]),
                )
                for row in chunk_rows
            ],
        )

    def _run_fts_query(
        self,
        conn: sqlite3.Connection,
        *,
        fts_query: str,
        domains: list[str] | None,
        limit: int,
    ) -> list[sqlite3.Row]:
        sql = """
            SELECT
                title,
                heading,
                domain,
                tags,
                content,
                chunk_id,
                doc_id,
                source_path,
                snippet(knowledge_chunks_fts, 4, '', '', ' … ', 32) AS excerpt,
                bm25(knowledge_chunks_fts, 5.0, 4.0, 3.0, 3.0, 1.0) AS rank_score
            FROM knowledge_chunks_fts
            WHERE knowledge_chunks_fts MATCH ?
        """
        params: list[object] = [fts_query]
        if domains:
            placeholders = ", ".join("?" for _ in domains)
            sql += f" AND domain IN ({placeholders})"
            params.extend(domains)
        sql += " ORDER BY rank_score ASC LIMIT ?"
        params.append(limit)
        return conn.execute(sql, params).fetchall()

    def search(
        self,
        query: str,
        *,
        domain: str | None = None,
        domains: list[str] | tuple[str, ...] | None = None,
        limit: int = 5,
        allow_fallback: bool = False,
    ) -> KnowledgeSearchResponse:
        """Run weighted BM25 search across indexed Roblox knowledge chunks.

        Supports singular `domain`, multi-domain `domains` (used by Phase 6
        specialized AI modes), and optional fallback fill from the full corpus
        when filtered domains return fewer than `limit` hits.
        """
        cleaned_query = query.strip()
        if not cleaned_query:
            raise ValidationDomainError("Search query cannot be empty.")

        safe_limit = max(1, min(20, int(limit)))
        norm_domain = _normalize_domain_filter(domain)
        norm_domains: list[str] | None = None
        if norm_domain:
            norm_domains = [norm_domain]
        elif domains:
            cleaned_list = list(
                dict.fromkeys(d.strip().lower() for d in domains if d and d.strip())
            )
            if cleaned_list:
                norm_domains = cleaned_list

        terms = extract_query_terms(cleaned_query)
        fts_query = build_fts5_query(cleaned_query)
        started = time.perf_counter()

        if not fts_query:
            return KnowledgeSearchResponse(
                query=cleaned_query,
                fts_query="",
                domain=norm_domain,
                latency_ms=round((time.perf_counter() - started) * 1000.0, 2),
                hits=[],
            )

        with self.db.session() as conn:
            rows = self._run_fts_query(
                conn,
                fts_query=fts_query,
                domains=norm_domains,
                limit=safe_limit,
            )
            if allow_fallback and norm_domains and len(rows) < safe_limit:
                seen_chunks = {row["chunk_id"] for row in rows}
                extra_rows = self._run_fts_query(
                    conn,
                    fts_query=fts_query,
                    domains=None,
                    limit=safe_limit,
                )
                for row in extra_rows:
                    if row["chunk_id"] not in seen_chunks:
                        rows.append(row)
                        seen_chunks.add(row["chunk_id"])
                        if len(rows) >= safe_limit:
                            break

        hits: list[KnowledgeSearchHit] = []
        for idx, row in enumerate(rows, start=1):
            haystack = (
                f"{row['title']} {row['heading']} {row['domain']} "
                f"{row['tags']} {row['content']}"
            ).lower()
            matched_terms = [t for t in terms if t in haystack]
            # SQLite bm25() returns negative scores (more negative = better match).
            raw_rank = float(row["rank_score"])
            positive_score = round(abs(raw_rank), 3)
            hits.append(
                KnowledgeSearchHit(
                    citation_id=f"KB-{idx}",
                    doc_id=row["doc_id"],
                    chunk_id=row["chunk_id"],
                    title=row["title"],
                    domain=row["domain"],
                    heading=row["heading"],
                    source_path=row["source_path"],
                    snippet=str(row["excerpt"]).strip(),
                    content=row["content"],
                    score=positive_score,
                    matched_terms=matched_terms,
                )
            )

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return KnowledgeSearchResponse(
            query=cleaned_query,
            fts_query=fts_query,
            domain=norm_domain,
            latency_ms=elapsed_ms,
            hits=hits,
        )

    def build_rag_context(
        self,
        query: str,
        *,
        domain: str | None = None,
        domains: list[str] | tuple[str, ...] | None = None,
        limit: int = 3,
        max_chars: int = 2000,
        allow_fallback: bool = False,
    ) -> RagContext:
        """Retrieve compact, hardware-budget-safe RAG context with citation tags."""
        if not query.strip():
            return RagContext(prompt_block="", citations=[])

        fts_query = build_fts5_query(query)
        if not fts_query:
            return RagContext(prompt_block="", citations=[])

        try:
            response = self.search(
                query,
                domain=domain,
                domains=domains,
                limit=limit,
                allow_fallback=allow_fallback,
            )
        except sqlite3.OperationalError:
            return RagContext(prompt_block="", citations=[])

        if not response.hits:
            return RagContext(prompt_block="", citations=[])

        sections: list[str] = []
        citations: list[KnowledgeCitation] = []
        used_chars = 0

        for hit in response.hits:
            remaining = max_chars - used_chars
            if remaining < 160:
                break
            excerpt = hit.content.strip()
            header = f"[{hit.citation_id}] {hit.title} — {hit.heading} ({hit.source_path})\n"
            body_budget = remaining - len(header) - 2
            if body_budget < 80:
                break
            if len(excerpt) > body_budget:
                excerpt = excerpt[: body_budget - 3].rstrip() + "..."
            block = f"{header}{excerpt}"
            sections.append(block)
            used_chars += len(block) + 2
            citations.append(
                KnowledgeCitation(
                    citation_id=hit.citation_id,
                    doc_id=hit.doc_id,
                    chunk_id=hit.chunk_id,
                    title=hit.title,
                    domain=hit.domain,
                    heading=hit.heading,
                    source_path=hit.source_path,
                    score=hit.score,
                )
            )

        if not sections:
            return RagContext(prompt_block="", citations=[])

        prompt_block = (
            "Local Roblox Knowledge Base References (cite using [KB-n] when relevant; "
            "do not invent undocumented APIs):\n\n" + "\n\n".join(sections)
        )
        return RagContext(prompt_block=prompt_block, citations=citations)
