import { FormEvent, Fragment, ReactNode, useCallback, useEffect, useState } from "react";
import {
  apiClient,
  type KnowledgeDocumentDetailPayload,
  type KnowledgeDocumentSummaryPayload,
  type KnowledgeReindexPayload,
  type KnowledgeSearchPayload,
  type KnowledgeStatsPayload,
} from "../services/apiClient";

function highlightText(text: string, terms: string[]): ReactNode {
  const uniqueTerms = Array.from(
    new Set(terms.map((t) => t.trim().toLowerCase()).filter((t) => t.length >= 2))
  );
  if (uniqueTerms.length === 0) return text;

  const escaped = uniqueTerms
    .sort((a, b) => b.length - a.length)
    .map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  const regex = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(regex);

  return parts.map((part, idx) =>
    uniqueTerms.includes(part.toLowerCase()) ? (
      <mark key={`${idx}-${part}`} className="kb-highlight">
        {part}
      </mark>
    ) : (
      <Fragment key={`${idx}-${part}`}>{part}</Fragment>
    )
  );
}

export function KnowledgePage() {
  const [stats, setStats] = useState<KnowledgeStatsPayload | null>(null);
  const [documents, setDocuments] = useState<KnowledgeDocumentSummaryPayload[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<KnowledgeDocumentDetailPayload | null>(null);
  const [activeDomain, setActiveDomain] = useState<string>("");
  const [query, setQuery] = useState("");
  const [searchResult, setSearchResult] = useState<KnowledgeSearchPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [searching, setSearching] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [loadingDoc, setLoadingDoc] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadCorpus = useCallback(async (domainFilter: string, signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [statsPayload, docsPayload] = await Promise.all([
        apiClient.getKnowledgeStats(signal),
        apiClient.listKnowledgeDocuments(domainFilter || undefined, signal),
      ]);
      setStats(statsPayload);
      setDocuments(docsPayload);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Failed to load local knowledge index.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadCorpus(activeDomain, controller.signal);
    return () => controller.abort();
  }, [activeDomain, loadCorpus]);

  const handleSelectDoc = async (docId: string) => {
    setLoadingDoc(true);
    setError(null);
    try {
      const detail = await apiClient.getKnowledgeDocument(docId);
      setSelectedDoc(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load document details.");
    } finally {
      setLoadingDoc(false);
    }
  };

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) return;
    setSearching(true);
    setError(null);
    setStatusMessage(null);
    try {
      const result = await apiClient.searchKnowledge({
        query: trimmed,
        domain: activeDomain || undefined,
        limit: 6,
      });
      setSearchResult(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Knowledge search failed.");
    } finally {
      setSearching(false);
    }
  };

  const handleReindex = async () => {
    setReindexing(true);
    setError(null);
    setStatusMessage(null);
    try {
      const report: KnowledgeReindexPayload = await apiClient.reindexKnowledge(false);
      setStatusMessage(
        `Index synced in ${report.duration_ms} ms (${report.indexed} added, ${report.updated} updated, ${report.skipped} unchanged, ${report.removed} removed).`
      );
      await loadCorpus(activeDomain);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reindex knowledge corpus.");
    } finally {
      setReindexing(false);
    }
  };

  const clearSearch = () => {
    setQuery("");
    setSearchResult(null);
  };

  return (
    <div className="page-stack">
      <section className={`panel ${stats?.fts5_ready ? "" : "panel--accent"}`}>
        <div className="panel-head-row">
          <div>
            <span className={`phase-pill ${stats?.fts5_ready ? "" : "phase-pill--amber"}`}>
              {loading
                ? "Loading Index..."
                : stats?.fts5_ready
                  ? "SQLite FTS5 Ready"
                  : "Index Unavailable"}
            </span>
            <h2 className="panel-title-lg">Roblox Knowledge Engine (Local FTS5 RAG)</h2>
            <p className="muted-copy">
              Offline documentation retrieval using SQLite FTS5 BM25 ranking. Grounding chunks and
              citations are injected directly into AI Workspace prompts with zero cloud vector DB
              overhead.
            </p>
          </div>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => void handleReindex()}
            disabled={reindexing || loading}
          >
            {reindexing ? "Reindexing..." : "Reindex Corpus"}
          </button>
        </div>

        {stats && (
          <div className="telemetry-row">
            <span className="phase-pill">Docs: {stats.total_documents}</span>
            <span className="phase-pill">Chunks: {stats.total_chunks}</span>
            <span className="phase-pill">Domains: {stats.domains.length}</span>
            <span className="phase-pill">Ranking: BM25</span>
          </div>
        )}

        {statusMessage && <p className="success-note">{statusMessage}</p>}
        {error && (
          <p className="error-note" role="alert">
            {error}
          </p>
        )}
      </section>

      <section className="panel">
        <h3 className="panel-title">Search Local Roblox Documentation</h3>
        <form className="kb-search-form" onSubmit={(e) => void handleSearch(e)}>
          <input
            type="search"
            aria-label="Search Roblox knowledge base"
            className="text-input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search e.g. DataStore UpdateAsync retry, RemoteEvent cooldown, --!strict..."
          />
          <button type="submit" className="btn-primary" disabled={searching || !query.trim()}>
            {searching ? "Searching..." : "Search Index"}
          </button>
          {searchResult && (
            <button type="button" className="btn-secondary" onClick={clearSearch}>
              Clear
            </button>
          )}
        </form>

        {stats && stats.domains.length > 0 && (
          <div className="tag-cloud" style={{ marginTop: "0.75rem" }}>
            <button
              type="button"
              className={`domain-chip domain-chip--btn ${activeDomain === "" ? "domain-chip--active" : ""}`}
              onClick={() => setActiveDomain("")}
            >
              All ({stats.total_documents})
            </button>
            {stats.domains.map((domain) => (
              <button
                key={domain}
                type="button"
                className={`domain-chip domain-chip--btn ${activeDomain === domain ? "domain-chip--active" : ""}`}
                onClick={() => setActiveDomain(domain)}
              >
                {domain}
              </button>
            ))}
          </div>
        )}

        {searchResult && (
          <div className="kb-results" aria-label="Search results">
            <div className="panel-head-row" style={{ marginTop: "0.9rem" }}>
              <span className="muted-copy">
                {searchResult.hits.length} hit{searchResult.hits.length === 1 ? "" : "s"} in{" "}
                {searchResult.latency_ms} ms
                {searchResult.domain ? ` (domain: ${searchResult.domain})` : ""}
              </span>
              {searchResult.fts_query && (
                <span className="phase-pill">FTS: {searchResult.fts_query}</span>
              )}
            </div>

            {searchResult.hits.length === 0 ? (
              <p className="muted-copy">No matching documentation chunks found.</p>
            ) : (
              <ul className="memory-list">
                {searchResult.hits.map((hit) => (
                  <li key={hit.chunk_id} className="memory-card">
                    <div className="transcript-meta">
                      <span className="phase-pill">{hit.citation_id}</span>
                      <span className="phase-pill">{hit.domain}</span>
                      <span>score: {hit.score.toFixed(2)}</span>
                      <span>{hit.source_path}</span>
                    </div>
                    <div className="memory-title">
                      {hit.title} — {hit.heading}
                    </div>
                    <p className="muted-copy" style={{ marginTop: "0.35rem" }}>
                      {highlightText(hit.snippet, hit.matched_terms)}
                    </p>
                    <div style={{ marginTop: "0.55rem" }}>
                      <button
                        type="button"
                        className="btn-secondary btn-compact"
                        onClick={() => void handleSelectDoc(hit.doc_id)}
                      >
                        Inspect Document
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>

      <section className="editor-split">
        <aside className="panel">
          <h3 className="panel-title">Indexed Documents ({documents.length})</h3>
          {documents.length === 0 ? (
            <p className="muted-copy">
              {loading ? "Loading corpus..." : "No documents indexed for this filter."}
            </p>
          ) : (
            <ul className="tree-list">
              {documents.map((doc) => (
                <li key={doc.id}>
                  <button
                    type="button"
                    className={`tree-item ${selectedDoc?.id === doc.id ? "tree-item--active" : ""}`}
                    onClick={() => void handleSelectDoc(doc.id)}
                  >
                    <span className="tree-service">
                      {doc.domain} · {doc.chunk_count} chunks
                    </span>
                    <span className="tree-path">{doc.title}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        <article className="panel">
          {loadingDoc ? (
            <p className="muted-copy">Loading document chunks...</p>
          ) : selectedDoc ? (
            <>
              <div className="panel-head-row">
                <div>
                  <span className="phase-pill">{selectedDoc.domain}</span>
                  <h3 className="panel-title-lg">{selectedDoc.title}</h3>
                  <p className="muted-copy">{selectedDoc.summary}</p>
                </div>
                <span className="phase-pill">{selectedDoc.source_path}</span>
              </div>
              {selectedDoc.tags.length > 0 && (
                <div className="tag-cloud" style={{ marginBottom: "0.85rem" }}>
                  {selectedDoc.tags.map((tag) => (
                    <span key={tag} className="domain-chip">
                      {tag}
                    </span>
                  ))}
                </div>
              )}
              <ul className="memory-list">
                {selectedDoc.chunks.map((chunk) => (
                  <li key={chunk.id} className="memory-card">
                    <div className="transcript-meta">
                      <span className="phase-pill">Chunk #{chunk.chunk_index + 1}</span>
                      <span>{chunk.heading}</span>
                      <span>~{chunk.token_estimate} tok</span>
                    </div>
                    <pre className="transcript-body">{chunk.content}</pre>
                  </li>
                ))}
              </ul>
            </>
          ) : (
            <>
              <h3 className="panel-title">Document Viewer</h3>
              <p className="muted-copy">
                Select any document on the left or click &ldquo;Inspect Document&rdquo; on a search
                hit to view its indexed FTS5 chunks and token estimates.
              </p>
            </>
          )}
        </article>
      </section>
    </div>
  );
}
