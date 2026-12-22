# DEVELOPMENT ROADMAP — IANKHIM ULTRA

> **Tagline:** *Your Roblox Development Intelligence*  
> **Hardware Target:** Intel Core i3-2100 | 12 GB RAM | GTX 660 2 GB | SSD | Windows 10 Pro (CPU-first inference)  
> **Audit Host (2026-12-22):** AMD Ryzen 3 3200G (4C/4T) | 8 GB RAM (~5.9 GB usable) | Radeon Vega 8 iGPU | Windows 10 Pro — *size Phase 4/9 defaults accordingly*

---

## Phase Overview

| Phase | Name | Status | Scope Summary |
|---|---|---|---|
| **1** | Project Foundation & Architecture | **Verified (Runtime Passed)** | Workspace audit, architecture docs, roadmap, repo scaffold, backend/frontend foundations, config/logging/health endpoints, verification scripts. |
| **2** | Frontend & Dashboard | **Verified (Runtime Passed)** | Dark developer shell, navigation rail, dashboard, responsive layout, module views wired to live `/api/v1/health` & `/api/v1/system/info` with honest phase gates. |
| **3** | Backend & Database | **Verified (Runtime Passed)** | SQLite WAL schema & migrations, projects, project_files, project_memories, conversations, messages, settings CRUD APIs, path-traversal guards. |
| **4** | Local AI Inference | **Hardened & Verified (Mock-Tested)** | Abstract `InferenceProvider`, Ollama HTTP adapter (no auto-pull), llama.cpp stub with read-only `.gguf` discovery, SSE streaming, configurable hardware profiles (`low_ram_cpu` / `legacy_cpu` / `modern_cpu` / `workstation_high` / `custom`), `SERVER_ACCESS_TOKEN` enforcement, atomic SQLite migrations, full `apiClient` wrappers. |
| **5** | Roblox Knowledge Engine | **Verified (Runtime Passed)** | Curated 11-doc Roblox/Luau Markdown corpus, heading-aware chunker, SQLite FTS5 BM25 RAG retriever, REST API, live Knowledge Base UI, and cited RAG injection in AI Workspace. |
| **6** | Specialized AI Modes | **Verified (Runtime Passed)** | 8 distinct mode orchestrators (Builder, Coder, Debugger, Architect, Planner, Auditor, Optimizer, Chat) with explicit output structures, auto RAG domain filtering, hardware-budgeted project memory injection (`[MEM-n]`), and live Workspace UI specs. |
| **7** | Complete Roblox Game Builder | **Verified (Runtime Passed)** | 7-genre modular builder (GDD, folder tree, strict `--!strict` Luau scripts, RemoteRegistry, DataService, Security/Economy/Progression/Gameplay/Npc services, dependency graph, validator, iterative save, RAG citations, Studio checklist, optional local AI enrichment). |
| **8** | Project Management & Export | **Verified (Runtime Passed)** | Full project CRUD/archive/filter, inline-editable project memory, virtual Roblox Explorer tree, pure-React syntax-highlighted Luau editor (`PATCH` rename/save, validation), export preview, and streaming Rojo-compatible `.zip` export (`default.project.json`, `README.md`, `project-manifest.json`, `MEMORY.md`). |
| **9** | Model Management | **Verified (Runtime Passed)** | Safe local `.gguf` directory scanner & library, Ollama connection test + setup guidance, stdlib CPU/RAM/GPU/VRAM detector, conservative compatibility advisor with upgrade simulation, per-mode provider/model overrides for all 8 modes, and tabbed Model Manager UI. (`llama-server` execution remains reserved.) |
| **10** | Roblox Studio Integration | **Code & Tests Verified (No Live Studio on Host)** | Localhost-only pairing bridge (`X-Studio-Token`), dry-run diff/conflict preview (`skip`/`keep_studio`/`overwrite_studio`), explicit approval gate, enhanced static Luau validator, downloadable companion plugin (`IANKHIM_ULTRA_StudioBridge.lua`), and `Studio Bridge` UI. |
| **11** | Testing & Optimization | Planned | End-to-end API/UI tests, Luau syntax linting hooks, RAG retrieval accuracy benchmarks, RAM/latency profiling on i3-2100. |
| **12** | Local & Own-Server Deployment | Planned | One-click Windows local launcher scripts, production static serving, Docker/reverse-proxy templates for self-hosted server deployment. |

---

## Detailed Phase Breakdown

### Phase 1: Project Foundation & Architecture (Implemented — Runtime Tests Pending)
- **Deliverables:**
  - `ARCHITECTURE.md`, `DEVELOPMENT_ROADMAP.md`, `PROJECT_PROGRESS.md`, `CHANGELOG.md`, `README.md`
  - `.gitignore`, `.env.example`, `frontend/.env.example`
  - `backend/` FastAPI foundation: `config.py`, `logging.py`, `exceptions.py`, `main.py`, `/api/v1/health`, `/api/v1/system/info`, `pytest` suite
  - `frontend/` React + TypeScript + Vite foundation: typed env, `apiClient.ts`, dark developer token stylesheet, minimal foundation status view connected to `/api/v1/health`
  - `scripts/verify-foundation.ps1` verification script
- **Exit Criteria:**
  - Foundation files cleanly structured with zero secret leaks and zero dummy UI buttons.
  - Structural verification passes; `pytest` and `vite build` ready to execute once Python 3.11+ and Node.js 20+ are installed.

### Phase 2: Frontend & Dashboard
- Dark developer IDE-inspired shell (no generic chat clone layout).
- Left rail navigation for all platform modules: Dashboard, AI Workspace, Game Builder, Projects, Code Viewer/Editor, Knowledge Base, Model Manager, Settings.
- Live backend health & active deployment mode indicator.
- Keyboard-friendly layout and responsive breakpoints.

### Phase 3: Backend & Database
- SQLite database initialization (`WAL` mode, foreign keys enabled).
- Tables: `projects`, `project_files`, `project_memories`, `conversations`, `messages`, `settings`.
- Full REST endpoints with Pydantic validation and automated `pytest` DB integration tests.

### Phase 4: Local AI Inference
- `InferenceProvider` base interface.
- `OllamaProvider` & `LlamaCppProvider` adapters with timeout/retry and SSE token streaming.
- Safe CPU defaults (`num_ctx=4096`, thread auto-tuning for 4 logical threads on i3-2100).

### Phase 5: Roblox Knowledge Engine
- Local `.md` docs for Roblox Services, Luau `--!strict`, Client-Server Security, DataStoreService, RemoteEvents, UI, Physics, NPCs, Multiplayer, Performance.
- Indexing pipeline into SQLite FTS5 + snippet highlighting + Knowledge Base UI browser/search.

### Phase 6: Specialized AI Modes
- Mode registry & prompt templates for Builder, Coder, Debugger, Architect, Planner, Auditor, Optimizer, Chat.
- Mode-specific RAG filtering and project memory injection.

### Phase 7: Complete Roblox Game Builder
- Multi-stage structured builder pipeline outputting:
  - GDD & system specs
  - Organized script files (`ServerScriptService`, `ReplicatedStorage`, `StarterPlayerScripts`, `StarterGui`)
  - RemoteEvent/RemoteFunction manifest & DataStore module
  - Studio testing checklist (clearly tagged as unverified until run in Roblox Studio).

### Phase 8: Project Management & Export
- Create/edit/archive Roblox projects.
- Virtual Roblox Explorer tree + syntax-highlighted Luau code viewer/editor.
- Project memory panel (persisted architecture decisions & constraints).
- Streaming `.zip` project export containing structured scripts, `README.md`, and `default.project.json`.

### Phase 9: Model Management
- Inspect local `.gguf` files and Ollama models.
- RAM budget advisor tailored to 12 GB RAM / CPU-only hosts.
- Switch active inference adapter & default model per mode.

### Phase 10: Roblox Studio Integration
- Rojo-compatible project structure + optional local Roblox Studio companion Lua plugin script to pull/sync files from IANKHIM ULTRA's local server.

### Phase 11: Testing & Optimization
- Full regression test suite (backend + frontend + RAG relevance tests).
- Memory/latency profiling on i3-2100 and bundle size optimization.

### Phase 12: Local & Own-Server Deployment
- Windows `.bat`/`.ps1` launcher for Local PC mode.
- Production server deployment guide + systemd/Docker/Caddy config for Own-Server mode.
