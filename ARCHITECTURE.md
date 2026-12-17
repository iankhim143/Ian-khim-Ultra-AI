# ARCHITECTURE — IANKHIM ULTRA

> **Tagline:** *Your Roblox Development Intelligence*  
> **Version:** 0.1.0 (Phase 1 — Foundation)  
> **Last Updated:** 2026-12-17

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

## 4. Target Directory Layout

```text
Ian khim Ultra/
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
│   │   ├── main.py                 # FastAPI app factory & middleware
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py       # API v1 router registry
│   │   │       └── health.py       # Health & non-secret runtime info
│   │   ├── core/
│   │   │   ├── config.py           # Typed pydantic-settings config
│   │   │   ├── exceptions.py       # Structured API error handling
│   │   │   └── logging.py          # Console + rotating file logs
│   │   └── schemas/
│   │       └── health.py           # Health & system status schemas
│   └── tests/
│       ├── test_config.py
│       └── test_health.py
├── frontend/
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── tsconfig.node.json
│   ├── vite.config.ts
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── config/
│       │   └── env.ts
│       ├── services/
│       │   └── apiClient.ts
│       └── styles/
│           └── tokens.css
├── knowledge/                      # Phase 5: Local Roblox & Luau KB docs
├── data/                           # Git-ignored runtime SQLite DB, logs, models
├── exports/                        # Git-ignored generated Roblox ZIP exports
└── scripts/
    └── verify-foundation.ps1       # Automated environment & foundation checks
```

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
- Backend validates all inputs via Pydantic schemas, enforces path-traversal checks on project file & ZIP export paths, and masks sensitive config values in `/api/v1/system/info`.
