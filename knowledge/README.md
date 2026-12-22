# IANKHIM ULTRA — Local Roblox & Luau Knowledge Corpus

This directory contains curated offline Markdown documentation indexed into SQLite FTS5 for deterministic BM25 retrieval (Phase 5 local RAG).

## Domains Covered (11)
1. `services` — Core Roblox Studio services
2. `luau` — Luau `--!strict` syntax and modern `task` library
3. `architecture` — Server-Client folder topology
4. `datastore` — `DataStoreService` retries, `UpdateAsync`, `BindToClose`
5. `remotes` — `RemoteEvent` / `RemoteFunction` validation & cooldowns
6. `ui` — Responsive `StarterGui` layout & `TweenService`
7. `physics` — Raycasting, `OverlapParams`, collision groups, network ownership
8. `npcs` — `PathfindingService` navigation & reliability
9. `multiplayer` — `StreamingEnabled`, Attributes, replication bandwidth
10. `security` — Exploit mitigation & anti-cheat checks
11. `performance` — Frame-time budgeting, pooling & connection cleanup

## Adding Custom Docs
Add any `.md` file with optional frontmatter (`title`, `domain`, `tags`, `summary`) and click **Reindex Corpus** in the Knowledge Base page (or call `POST /api/v1/knowledge/reindex`). `README.md` is automatically skipped by the indexer.
