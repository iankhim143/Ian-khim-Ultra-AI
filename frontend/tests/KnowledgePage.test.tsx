import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { KnowledgePage } from "../src/pages/KnowledgePage";

const MOCK_STATS = {
  total_documents: 2,
  total_chunks: 4,
  domains: ["datastore", "remotes"],
  fts5_ready: true,
  last_updated_at: "2026-12-22T12:00:00+00:00",
};

const MOCK_DOCS = [
  {
    id: "doc-ds",
    source_path: "04-datastore-patterns.md",
    title: "DataStoreService Persistence and Retry Patterns",
    domain: "datastore",
    tags: ["DataStoreService", "UpdateAsync"],
    summary: "Reliable player data persistence.",
    chunk_count: 2,
    updated_at: "2026-12-22T12:00:00+00:00",
  },
  {
    id: "doc-rem",
    source_path: "05-remotes-and-security.md",
    title: "RemoteEvents, RemoteFunctions, and Network Security",
    domain: "remotes",
    tags: ["RemoteEvent", "cooldown"],
    summary: "Server-authoritative remote validation.",
    chunk_count: 2,
    updated_at: "2026-12-22T12:00:00+00:00",
  },
];

const MOCK_DETAIL = {
  ...MOCK_DOCS[0],
  chunks: [
    {
      id: "chunk-1",
      chunk_index: 0,
      heading: "Core Reliability Rules",
      content: "Always wrap UpdateAsync inside pcall with exponential backoff.",
      token_estimate: 16,
    },
  ],
};

describe("KnowledgePage (Phase 5)", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("loads FTS5 index stats, searches safely with highlights, inspects docs, and reindexes", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/knowledge/stats")) {
          return { ok: true, status: 200, json: async () => MOCK_STATS };
        }
        if (url.includes("/api/v1/knowledge/documents/doc-ds")) {
          return { ok: true, status: 200, json: async () => MOCK_DETAIL };
        }
        if (url.includes("/api/v1/knowledge/documents")) {
          return { ok: true, status: 200, json: async () => MOCK_DOCS };
        }
        if (url.endsWith("/api/v1/knowledge/search")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              query: "UpdateAsync",
              fts_query: '"updateasync"',
              domain: null,
              latency_ms: 1.4,
              hits: [
                {
                  citation_id: "KB-1",
                  doc_id: "doc-ds",
                  chunk_id: "chunk-1",
                  title: "DataStoreService Persistence and Retry Patterns",
                  domain: "datastore",
                  heading: "Core Reliability Rules",
                  source_path: "04-datastore-patterns.md",
                  snippet: "Prefer UpdateAsync over SetAsync.",
                  content: "Prefer UpdateAsync over SetAsync.",
                  score: 3.45,
                  matched_terms: ["updateasync"],
                },
              ],
            }),
          };
        }
        if (url.endsWith("/api/v1/knowledge/reindex")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              indexed: 0,
              updated: 0,
              skipped: 2,
              removed: 0,
              total_documents: 2,
              total_chunks: 4,
              duration_ms: 2.1,
            }),
          };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      })
    );

    render(<KnowledgePage />);

    await waitFor(() => {
      expect(screen.getByText("SQLite FTS5 Ready")).toBeInTheDocument();
    });
    expect(screen.getByText("Docs: 2")).toBeInTheDocument();
    expect(screen.getByText("Chunks: 4")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Search Roblox knowledge base"), {
      target: { value: "UpdateAsync" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search Index" }));

    await waitFor(() => {
      expect(screen.getByLabelText("Search results")).toBeInTheDocument();
    });
    const results = screen.getByLabelText("Search results");
    expect(within(results).getByText("KB-1")).toBeInTheDocument();
    expect(within(results).getByText("UpdateAsync", { selector: "mark" })).toBeInTheDocument();

    fireEvent.click(within(results).getByRole("button", { name: "Inspect Document" }));
    await waitFor(() => {
      expect(screen.getByText("Chunk #1")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Reindex Corpus" }));
    await waitFor(() => {
      expect(screen.getByText(/Index synced in 2.1 ms/)).toBeInTheDocument();
    });
  });
});
