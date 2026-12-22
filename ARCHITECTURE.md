# ARCHITECTURE — IANKHIM ULTRA

> **Tagline:** *Your Roblox Development Intelligence*  
> **Version:** 0.10.0-phase10 (Phases 1–10 implemented; automated tests verified; live Ollama & Studio host tests pending)  
> **Last Updated:** 2026-12-22

---

## 1. Architectural Vision & Principles

**IANKHIM ULTRA** is an independent, self-hosted AI engineering platform purpose-built for Roblox game development (Luau scripting, multi-script system generation, multiplayer architecture, auditing, optimization, and Studio-ready project export).

### Core Design Principles
1. **Zero Paid Third-Party AI Dependency:** No OpenAI, Anthropic, Gemini, Groq, or OpenRouter keys required. All inference runs locally or on the user's own server through replaceable adapters (`Ollama` and `llama.cpp` GGUF).
2. **Honesty & Transparency:** Branding an open-weight model inside IANKHIM ULTRA is orchestration, system prompting, and local RAG — never falsely presented as training a new foundation model. Generated code is explicitly marked unverified until tested in Roblox Studio or an automated runner.
3. **Hardware-First Engineering (CPU-Prioritized):** Designed around the target workstation:
   - **CPU:** Intel Core i3-2100 (2 cores / 4 threads, Sandy Bridge — supports SSE4.2 / AVX1, **does NOT support AVX2**)
   - **RAM:** 12 GB DDR3
   - **GPU:** NVIDIA GTX 660 2 GB VRAM (Kepler, compute capability 3.0 — insufficient VRAM and legacy CUDA support for modern LLM inference)
   - **Storage:** SSD
   - **OS:** Windows 10 Pro (64-bit)
   - **Implication:** Default to CPU inference (`n_gpu_layers = 0` or optional tiny offload only if explicitly verified), AVX1/non-AVX2 compatible `llama.cpp` or Ollama builds, small GGUF quantizations (`Q4_K_M`, `Q4_0`, `Q5_K_M`) in the 1.5B–4B parameter range (`~1.2 GB – 2.8 GB` RAM footprint), conservative context lengths (`4096–8192` tokens), and low memory overhead for the web server and database.
   - **Audit Host Note (2026-12-22):** The current audit workstation is **AMD Ryzen 3 3200G (4C/4T)**, **8 GB DDR4-2667 (5.9 GB usable RAM after ~2 GB Vega 8 iGPU reservation)**, **AMD Radeon Vega 8**, **Windows 10 Pro (10.0.19045)**. Because usable RAM is 5.9 GB (less than half the 12 GB target), model selection should also support 1.5B–2B quantized models with tight context budgets (`2048–4096`).
4. **Decoupled Frontend & Backend:** Strict separation between the React/TypeScript UI and the FastAPI Python backend. No secrets ever enter frontend bundles or client code.
5. **Modular Roblox Output:** Game Builder produces organized multi-file Roblox architectures (`ServerScriptService`, `ReplicatedStorage`, `StarterPlayerScripts`, `StarterGui`, `ServerStorage`) rather than monolithic single-file scripts.

---

## 2. High-Level System Architecture

```text
+-------------------------------------------------------------------+
|                     FRONTEND (React + TypeScript + Vite)          |
|  - Dark Developer UI (Dashboard, AI Workspace, Game Builder,      |
|    Code Viewer/Editor, Project Manager, Knowledge Base, Models,   |
|    Settings, ZIP Export)                                          |
+---------------------------------+---------------------------------+
                                  | HTTP REST + SSE Streaming (/api/v1/*)
                                  v
+-------------------------------------------------------------------+
|                     BACKEND (Python + FastAPI)                    |
|                                                                   |
|  +------------------+  +------------------+  +-----------------+  |
|  | API Gateway      |  | Mode Orchestrator|  | Game Builder    |  |
|  | Validation (Pyd) |  | 8 Roblox Modes   |  | Multi-File Gen  |  |
|  +--------+---------+  +--------+---------+  +--------+--------+  |
|           |                     |                     |           |
|           +---------------------+---------------------+           |
|                                 |                                 |
|  +------------------------------v------------------------------+  |
|  |                  Core Domain Services                       |  |
|  |  - Project & Memory Service   - ZIP Export Service          |  |
|  |  - Conversation Service       - Studio Bridge (Phase 10)    |  |
|  +--------+----------------------------------+-----------------+  |
|           |                                  |                    |
|  +--------v---------+               +--------v-----------------+  |
|  | Knowledge Engine |               | Inference Adapter Layer  |  |
|  | (Local RAG)      |               | (Abstract Base Adapter)  |  |
|  | - SQLite FTS5    |               |  - OllamaAdapter         |  |
|  | - Chunk Indexer  |               |  - LlamaCppAdapter       |  |
|  | - Luau/Roblox KB |               |  - Mock/Health Adapter   |  |
|  +--------+---------+               +--------+-----------------+  |
|           |                                  |                    |
+-----------|----------------------------------|--------------------+
            v                                  v
+-----------------------+          +-------------------------------+
| Persistent Storage    |          | Self-Hosted Inference Runtime |
| - SQLite (iankhim.db) |          | - Ollama (localhost:11434)    |
| - /data/projects      |          | - llama.cpp server (:8080)    |
| - /data/models (GGUF) |          | - Local GGUF Weights (CPU)    |
| - /knowledge (docs)   |          +-------------------------------+
| - /exports (ZIPs)     |
+-----------------------+
```

---

## 3. Technology Stack Selection

| Layer | Choice | Rationale |
|---|---|---|
| **Backend Framework** | Python 3.11+ / FastAPI / Uvicorn | Lightweight RAM footprint, Pydantic v2 validation, native SSE streaming for LLM tokens, clean OpenAPI schema, stdlib `sqlite3` & `zipfile`, seamless integration with local AI tooling. |
| **Database** | SQLite (WAL mode + FTS5) | Zero external DB service overhead (crucial for 12 GB RAM), single-file backup/portability, built-in full-text search (FTS5) for local RAG and project/history search. |
| **Frontend** | React 18 + TypeScript + Vite | Fast HMR, strict type safety, small production static bundle that FastAPI or Nginx can serve cleanly in Own-Server mode. |
| **AI Inference** | Adapter Pattern: `Ollama` HTTP API + `llama.cpp` (`llama-server` / GGUF) | Works out-of-the-box on Windows CPU, easily swaps models, supports both local PC and remote self-hosted server endpoints. |
| **Local RAG** | Local Markdown/JSON Roblox KB + SQLite FTS5 BM25 ranking (optional CPU embeddings later) | Fast (<15 ms) retrieval on Core i3-2100 with zero extra GPU/RAM burden; deterministic citations. |
| **Testing** | `pytest` + `httpx` (Backend), `vitest` + `tsc` (Frontend), PowerShell structural verifier | Full automated testing across API, config, DB, RAG, and UI components. |

---

## 4. Current Directory Layout (Audited 2026-12-22)

```text
Ian-khim-Ultra-AI-main/
├── ARCHITECTURE.md
├── DEVELOPMENT_ROADMAP.md
├── PROJECT_PROGRESS.md
├── CHANGELOG.md
├── README.md
├── .env.example
├── .gitignore
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                 # FastAPI app factory, CORS, lifespan DB init
│   │   ├── ai/                     # Phase 4: provider-independent inference
│   │   │   ├── base.py             # Abstract InferenceProvider ABC
│   │   │   ├── exceptions.py       # ProviderUnavailable / ModelNotFound / Timeout
│   │   │   ├── hardware.py         # Configurable CPU/Ryzen profiles + RAM probe
│   │   │   ├── gguf_manager.py     # Phase 9: safe bounded-depth GGUF scanner
│   │   │   ├── advisor.py          # Phase 9: hardware detector & RAM/VRAM advisor
│   │   │   ├── modes.py            # Phase 6: 8 specialized mode specs & output contracts
│   │   │   ├── orchestrator.py     # Phase 6: ModeOrchestrator (auto RAG domains + memory)
│   │   │   ├── registry.py         # Provider factory
│   │   │   ├── service.py          # InferenceService (.env + SQLite + per-mode overrides)
│   │   │   ├── types.py            # ChatMessage, ModelInfo, StreamChunk, etc.
│   │   │   └── providers/          # ollama.py (live), llamacpp.py (Phase 9 stub)
│   │   ├── api/v1/
│   │   │   ├── router.py           # API v1 router registry
│   │   │   ├── health.py           # /health & /system/info
│   │   │   ├── builder.py          # Phase 7: /genres, /preview, /generate, /projects/{id}/validate
│   │   │   ├── inference.py        # /status, /models, /profiles, /modes, /generate, /stream (RAG)
│   │   │   ├── knowledge.py        # /stats, /documents, /search, /reindex (SQLite FTS5)
│   │   │   ├── models.py           # Phase 9: /overview, /gguf/*, /ollama/test, /hardware, /advisor, /modes
│   │   │   ├── projects.py         # Projects, files (incl. PATCH rename), memories, & ZIP export
│   │   │   ├── studio.py           # Phase 10: localhost pairing bridge, sync preview/apply, Luau validator
│   │   │   ├── conversations.py    # Conversations & messages CRUD
│   │   │   └── settings.py         # Non-secret SQLite settings CRUD
│   │   ├── builder/                # Phase 7: modular Roblox Game Builder
│   │   │   ├── generator.py        # 7 genre blueprints & strict Luau file generator
│   │   │   ├── validator.py        # Placement, strict, security & cycle validator
│   │   │   └── service.py          # RAG citations, optional AI, iterative workspace save
│   │   ├── studio/                 # Phase 10: authorized local Roblox Studio integration
│   │   │   ├── bridge.py           # Pairing token lifecycle, SHA-256 sync preview/apply
│   │   │   ├── luau_validator.py   # Static Luau syntax, module, remote & boundary checks
│   │   │   └── plugin_source.py    # Downloadable IANKHIM_ULTRA_StudioBridge.lua plugin
│   │   ├── knowledge/              # Phase 5: local SQLite FTS5 RAG engine
│   │   │   ├── chunker.py          # Stdlib frontmatter parser & heading-aware chunker
│   │   │   ├── query.py            # Syntax-safe FTS5 query sanitizer
│   │   │   └── service.py          # Incremental SHA-256 indexer, BM25 search, citations
│   │   ├── core/
│   │   │   ├── config.py           # Typed pydantic-settings config (v0.10.0)
│   │   │   ├── exceptions.py       # Structured API error handling
│   │   │   ├── logging.py          # Console + rotating file logs
│   │   │   ├── security.py         # Constant-time SERVER_ACCESS_TOKEN middleware
│   │   │   └── validators.py       # Path-traversal, secret-key, & setting value checks
│   │   ├── db/
│   │   │   ├── connection.py       # DatabaseManager (SQLite WAL + FK)
│   │   │   ├── dependencies.py     # FastAPI get_db dependency
│   │   │   └── migrations.py       # Versioned migrations 001 (core) & 002 (FTS5 KB)
│   │   ├── schemas/                # health, builder, inference, knowledge, models, projects, studio, conversations, settings
│   │   └── services/               # common, project, export, conversation, settings
│   └── tests/                      # conftest + 12 unit/API/DB/RAG/mode/builder/export/model/studio test modules
├── frontend/
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   ├── vite.config.ts
│   ├── vitest.config.ts
│   ├── src/
│   │   ├── main.tsx
│   │   ├── vite-env.d.ts           # Vite client ambient types for import.meta.env
│   │   ├── App.tsx
│   │   ├── config/env.ts
│   │   ├── hooks/
│   │   │   ├── useBackendStatus.ts
│   │   │   └── useInferenceStatus.ts
│   │   ├── services/apiClient.ts
│   │   ├── types/navigation.ts
│   │   ├── components/             # Icons, LuauCodeHighlighter, ModuleNotice, Sidebar, StatusBar, TopBar
│   │   ├── pages/                  # DashboardPage, EditorPage, GameBuilderPage, KnowledgePage, ModelsPage, ModulePages, StudioPage, WorkspacePage, ProjectsPage, SettingsPage
│   │   ├── utils/                  # robloxTree.ts (virtual Explorer tree & download helper)
│   │   └── styles/                 # tokens.css, layout.css
│   └── tests/                      # setup, env, apiClient, App, EditorPage, GameBuilderPage, KnowledgePage, ModelsPage, ProjectsPage, StudioPage, WorkspacePage
├── knowledge/                      # 11 curated Roblox/Luau Markdown docs (Phase 5 corpus)
│   └── README.md
└── scripts/
    └── verify-foundation.ps1       # Automated structural verification checks
```

> Runtime directories `data/` and `exports/` are git-ignored and created automatically on backend startup.

---

## 5. Core Subsystems (Planned Across Phases)

### 5.1 Replaceable Inference Adapter Layer (Phase 4 & Phase 9)
All AI modes communicate through an abstract `InferenceProvider` interface:
- `health_check() -> ProviderStatus`
- `list_models() -> list[ModelInfo]`
- `generate(messages, options) -> InferenceResponse`
- `stream(messages, options) -> AsyncIterator[StreamChunk]`

Implementations:
- `OllamaProvider`: Connects to `OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`).
- `LlamaCppProvider`: Connects to `LLAMACPP_BASE_URL` (`llama-server` OpenAI-compatible local endpoint) and reads local `.gguf` metadata from `MODELS_DIR` without requiring external APIs.

### 5.2 Specialized AI Modes (Phase 6)
1. **Builder** — Generates complete game systems across Server/Client/Shared boundaries.
2. **Coder** — Writes clean, idiomatic, typed Luau (`--!strict`) scripts.
3. **Debugger** — Diagnoses Roblox runtime errors, replication bugs, race conditions, and memory leaks.
4. **Architect** — Designs scalable multiplayer topologies, RemoteEvent contracts, and data schemas.
5. **Planner** — Produces phased milestones, task breakdowns, and scope plans.
6. **Auditor** — Reviews existing Luau code for exploit vectors, client trust bugs, DataStore risks, and anti-patterns.
7. **Optimizer** — Improves frame time, network bandwidth, instance streaming, and memory usage.
8. **Chat** — Fast Roblox development Q&A grounded in local RAG docs.

### 5.3 Roblox Game Builder Pipeline (Phase 7)
Transforms a user's game concept into a structured project bundle:
1. Game Design Document (core loop, mechanics, progression, economy, UI map)
2. Service & Folder Tree (`ReplicatedStorage`, `ServerScriptService`, `ServerStorage`, `StarterPlayer`, `StarterGui`)
3. Modular Luau scripts (`Script`, `LocalScript`, `ModuleScript`)
4. Remote contracts (`RemoteEvent` / `RemoteFunction` registry + server validation)
5. DataStore persistence layer (session locking / retry pattern)
6. Manual verification & Roblox Studio testing checklist (explicitly labeled as requiring Studio testing)

### 5.4 Local Roblox Knowledge Engine (Phase 5)
Curated local Markdown knowledge packs covering:
- Roblox Services (`Players`, `ReplicatedStorage`, `ServerScriptService`, `DataStoreService`, `RunService`, `CollectionService`, `TweenService`, `UserInputService`, `PathfindingService`)
- Luau syntax & type annotations (`--!strict`)
- Client-server replication & security (never trusting the client)
- DataStore patterns & rate-limit handling
- UI architecture, Physics, NPCs/AI, Multiplayer, and Performance optimization
Indexed in SQLite FTS5 for deterministic, offline retrieval injected into prompt context with source citations.

### 5.5 Deployment Modes (Phase 1 & Phase 12)
- **Mode A (`local`):** Bound to `127.0.0.1`, Vite dev server or FastAPI serving built static assets, local SQLite file, local Ollama/llama.cpp on CPU.
- **Mode B (`server`):** Bound to `0.0.0.0` behind a reverse proxy (Caddy/Nginx), strict `CORS_ORIGINS`, optional server-side auth token/access guard, configurable remote/internal inference host, persistent volume paths.

---

## 6. Security & Configuration Boundaries
- Secrets and deployment overrides live exclusively in `.env` (never committed; `.env.example` documents safe placeholders).
- Frontend reads only `VITE_*` public settings (`VITE_API_BASE_URL`).
- Backend validates all inputs via Pydantic schemas, enforces path-traversal checks on project file paths, rejects secret-like keys in `/api/v1/settings`, and masks sensitive config values in `/api/v1/system/info`.
- **Server Auth Enforcement (Hardened 2026-12-22):** `ServerAccessTokenMiddleware` enforces `SERVER_ACCESS_TOKEN` in `server` deployment mode using constant-time `hmac.compare_digest` (`Authorization: Bearer` or `X-Access-Token`), leaving `/api/v1/health`, docs, and `OPTIONS` preflight accessible.
- **Settings Alignment & Validation (Hardened 2026-12-22):** `/api/v1/settings` validates setting keys and values (providers, hardware profiles, numeric bounds, URL schemes, control characters). `/api/v1/system/info` and `InferenceService` both reflect persisted SQLite overrides merged safely with `.env` defaults.
- **Atomic SQLite Migrations (Hardened 2026-12-22):** `DatabaseManager.initialize()` sets persistent `WAL` mode once and executes split migration statements inside an explicit `BEGIN IMMEDIATE` transaction with full rollback on error.
