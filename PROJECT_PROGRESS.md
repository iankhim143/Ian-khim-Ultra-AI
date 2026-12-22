# PROJECT PROGRESS — IANKHIM ULTRA

**Last Updated:** 2026-12-22  
**Current Phase:** Phase 10 — Roblox Studio Integration (Code & Automated Tests Verified; Live Studio Host Test Unavailable)  
**Overall Status:** Phases 1–10 complete and verified (**`verify-foundation.ps1`: 119 passed, 0 failed, 0 skipped**; **76/76 backend `pytest`**, **20/20 frontend `vitest`**, **`tsc -b && vite build` passed**). Roblox Studio & Rojo are not installed on this workstation, so live in-Studio plugin execution remains untested. **Phase 11 has NOT been started.**

---

## 1. Environment, Hardware & Git Status Check (2026-12-22)

- **Workspace Path:** `c:\Users\user\Downloads\Ian-khim-Ultra-AI-main\Ian-khim-Ultra-AI-main`
- **Git Status:** `git version 2.56.1.windows.2` installed; initialized and tracked on branch `main` (`origin/main`).
- **Installed Runtimes (Verified):**
  - **Git:** `2.56.1.windows.2` (`C:\Program Files\Git\cmd\git.exe`)
  - **Python:** `3.15.3` (`C:\Python315\python.exe`, `py -3.15`) — **split installation**: executables in `C:\Python315\`, stdlib/pip/Scripts in `C:\Users\user\AppData\Local\Programs\Python\Python315\`. `python` on PATH still hits the WindowsApps Store stub.
  - **Node.js:** `v26.15.1` (`C:\Program Files\nodejs\node.exe`)
  - **npm:** `11.21.3` (`npm.cmd` works; `npm.ps1` blocked by PowerShell execution policy)
- **Current Host Hardware (Observed):**
  - **CPU:** AMD Ryzen 3 3200G with Radeon Vega Graphics (4 cores / 4 threads)
  - **RAM:** 8 GB DDR4-2667 installed (~5.9 GB usable; ~2 GB reserved for iGPU)
  - **GPU:** AMD Radeon(TM) Vega 8 Graphics
  - **OS:** Microsoft Windows 10 Pro (10.0.19045, 64-bit)
  - *Note:* Original architecture docs target Intel Core i3-2100 / 12 GB RAM / GTX 660 2 GB. The current host has a newer CPU (4C/4T) but **significantly less usable RAM (5.9 GB vs 12 GB)**, which constrains Phase 4/9 local model sizing.
- **Missing AI / Studio Runtimes (Not Required Until Phases 4/10):** `ollama`, `llama-server`, `rojo`.
- **Local Artifacts Created / Present:** `backend/.venv/` (Python 3.15.3, all wheels), `frontend/node_modules/`, `frontend/package-lock.json`, `data/iankhim_ultra.db`, `data/logs/iankhim_ultra.log`. Still absent: `.git`, `.env`, `frontend/.env`, `exports/`.

---

## 2. Completed Work

### Phase 1: Project Foundation & Architecture
- [x] Workspace & environment audit, `ARCHITECTURE.md`, `DEVELOPMENT_ROADMAP.md`, `PROJECT_PROGRESS.md`, `CHANGELOG.md`, `README.md`.
- [x] `.gitignore`, `.env.example`, `frontend/.env.example`, FastAPI core (`config.py`, `logging.py`, `exceptions.py`, `/health`, `/system/info`), `scripts/verify-foundation.ps1`.

### Phase 2: Frontend & Dashboard
- [x] Responsive dark developer IDE shell (`Sidebar`, `TopBar`, `StatusBar`, `DashboardPage`, module views, `tokens.css`, `layout.css`).
- [x] `vitest` test setup (`vitest.config.ts`, `setup.ts`, `apiClient.test.ts`, `App.test.tsx`).

### Phase 3: Backend & Database
- [x] **SQLite Persistence & Migrations (`backend/app/db/`):**
  - `DatabaseManager` (`connection.py`) with `WAL` mode, `foreign_keys = ON`, `busy_timeout = 5000`, and transactional sessions.
  - Idempotent startup migration runner (`migrations.py`) creating `projects`, `project_files`, `project_memories`, `conversations`, `messages`, `settings`, and `schema_migrations`.
  - Wired into FastAPI `lifespan` (`main.py`) and reported via `database_ready` in `/api/v1/system/info`.
- [x] **Validation & Security (`backend/app/core/validators.py`, `exceptions.py`):**
  - `normalize_virtual_file_path` rejecting `..`, leading slashes, Windows drive letters, backslashes, null bytes, and empty segments.
  - `validate_setting_key` rejecting secret-like keys (`secret`, `token`, `password`, `api_key`, `private_key`).
- [x] **REST API v1 & Services:**
  - `projects.py` + `ProjectService`: CRUD for projects, virtual files (upsert/delete), and project memories.
  - `conversations.py` + `ConversationService`: CRUD for conversations and messages.
  - `settings.py` + `SettingsService`: persistent non-secret user preferences.
- [x] **Frontend Phase 3 Wiring:**
  - Extended `apiClient.ts` for projects, memories, and settings.
  - Implemented SQLite-backed `ProjectsPage.tsx` (create/delete projects & memories) and `SettingsPage.tsx` (read/save persistent preferences).
- [x] **Integration & Component Tests Added:**
  - `backend/tests/conftest.py`, `test_database.py`, `test_projects_api.py`, `test_conversations_settings_api.py`, updated `test_health.py`.
  - `frontend/tests/ProjectsPage.test.tsx`.

### Phase 4: Local AI Inference (Implemented — 2026-12-22)
- [x] **Provider-Independent AI Architecture (`backend/app/ai/`):**
  - Abstract `InferenceProvider` interface (`base.py`), typed contracts (`types.py`), and structured AI exceptions (`exceptions.py`).
  - `OllamaProvider` (`providers/ollama.py`): `/api/tags` probe & model listing, `/api/chat` generate & NDJSON streaming, `:latest` tag normalization, CPU-safe options, **never auto-pulls models** and **never loads on startup**.
  - `LlamaCppProvider` (`providers/llamacpp.py`): honest registered placeholder stub preserving pluggable architecture for Phase 9.
  - `registry.py` factory + `service.py` orchestration merging `.env` defaults with validated SQLite `settings` overrides and optional conversation persistence.
- [x] **Hardware-Aware Profile System (`backend/app/ai/hardware.py`):**
  - Configurable profiles: `low_ram_cpu` (6–8 GB usable RAM), `legacy_cpu` (default: i3-2100 / 12 GB RAM), `modern_cpu` (future Ryzen 5 / 16 GB), `workstation_high` (future Ryzen 7 / 32 GB+), and `custom`.
  - Stdlib-only host RAM detector (`detect_host_memory_gb`) requiring zero extra dependencies.
- [x] **Modular 8-Mode Registry (`backend/app/ai/modes.py`):**
  - Base prompt templates for `builder`, `coder`, `debugger`, `architect`, `planner`, `auditor`, `optimizer`, and `chat` (transparent local orchestration identity; Luau `--!strict` guidance; unverified-in-Studio reminder).
- [x] **REST & SSE API (`backend/app/api/v1/inference.py`, `schemas/inference.py`):**
  - `GET /api/v1/inference/status`, `/models`, `/profiles`, `/modes`; `POST /api/v1/inference/generate`, `/stream` (`text/event-stream`).
  - Updated `/api/v1/health` phase to `phase-4-inference`.
- [x] **Frontend Phase 4 Wiring:**
  - Extended `apiClient.ts` with typed inference endpoints & SSE `ReadableStream` parser (`AbortSignal` support).
  - Added `useInferenceStatus.ts` hook.
  - Implemented live `WorkspacePage.tsx` (8-mode selector, installed model picker, honest offline/missing-model errors, SSE streaming transcript, Stop button, Studio verification disclaimer).
  - Upgraded `ModelsPage` in `ModulePages.tsx` (live provider status, installed models table, hardware profile & host RAM readout, manual `ollama pull` commands).
  - Extended `SettingsPage.tsx` with `hardware_profile`, `ollama_base_url`, and `inference_max_tokens` (saved to SQLite and applied by `InferenceService`).
- [x] **Mocked Automated Tests (No Model Download Required):**
  - `backend/tests/test_inference.py` (7 test suites covering profiles, 8 modes, Ollama mock transport, errors, NDJSON streaming, llama.cpp stub, SQLite overrides, conversation persistence, SSE endpoint).
  - `frontend/tests/WorkspacePage.test.tsx` (offline error state + mocked SSE streaming transcript).

### Pre-Phase 4 Hardening & GGUF Readiness (Completed — 2026-12-22)
- [x] **Server Auth Enforcement (`backend/app/core/security.py`, `main.py`):** Added `ServerAccessTokenMiddleware` enforcing `SERVER_ACCESS_TOKEN` via constant-time `hmac.compare_digest` (`Authorization: Bearer` or `X-Access-Token`) on `/api/v1/*` routes when `DEPLOYMENT_MODE=server`. Leaves `/api/v1/health`, docs, and `OPTIONS` preflight public; logs a warning if `server` mode runs without a token.
- [x] **Settings Validation & Sync (`validators.py`, `settings_service.py`, `health.py`, `SettingsPage.tsx`):** Added strict value validation (`inference_provider`, `hardware_profile`, integer bounds, URL scheme checks, control-character rejection), synced `/api/v1/system/info` with persisted SQLite preferences, surfaced online load errors in `SettingsPage.tsx`, added `AbortController` cleanup to `SettingsPage.tsx` & `ProjectsPage.tsx`, and refreshed runtime telemetry after saving.
- [x] **Complete Frontend API Client (`apiClient.ts`):** Added typed wrappers for `updateProject`, `listProjectFiles`, `upsertProjectFile`, `deleteProjectFile`, `updateProjectMemory`, `listConversations`, `createConversation`, `getConversation`, `updateConversation`, `deleteConversation`, `addMessage`, and `deleteSetting`.
- [x] **Atomic SQLite Migrations & One-Time WAL (`connection.py`):** Replaced implicit-commit `executescript()` with `split_sql_statements()` inside `BEGIN IMMEDIATE` / `COMMIT` / `ROLLBACK` transactions; moved `PRAGMA journal_mode = WAL;` to one-time initialization.
- [x] **Version Reconciliation (`0.4.0`):** Aligned `config.py`, `pyproject.toml`, `.env.example`, `package.json`, `package-lock.json`, `StatusBar.tsx`, `TopBar.tsx`, `DashboardPage.tsx`, `ModulePages.tsx`, and `App.test.tsx`. Updated `verify-foundation.ps1` to auto-detect `backend/.venv/Scripts/python.exe`.
- [x] **Read-Only Local GGUF Discovery (`llamacpp.py`, `registry.py`, `service.py`):** Added `scan_local_gguf_models()` so `LlamaCppProvider` honestly reports `.gguf` files in `data/models/` without loading or downloading anything.
- [x] **Tests Added (`test_security_and_hardening.py`, `apiClient.test.ts`):** 17 new backend test cases + 1 comprehensive frontend API client test covering every fix.

### Phase 5: Roblox Knowledge Engine — SQLite FTS5 RAG (Completed — 2026-12-22)
- [x] **Curated Offline Roblox/Luau Corpus (`knowledge/`):** Added 11 structured Markdown docs with lightweight frontmatter covering `services`, `luau` (`--!strict`), `architecture`, `datastore`, `remotes`, `ui`, `physics`, `npcs`, `multiplayer`, `security`, and `performance`.
- [x] **SQLite FTS5 Schema Migration (`002_knowledge_fts5` in `backend/app/db/migrations.py`):** Added `knowledge_documents`, `knowledge_chunks`, and `knowledge_chunks_fts` virtual table (`porter unicode61`).
- [x] **Knowledge Engine (`backend/app/knowledge/`):**
  - `chunker.py`: Pure-stdlib frontmatter parser + heading-aware chunker preserving fenced Luau blocks and conservative token estimates.
  - `query.py`: Syntax-safe FTS5 query tokenizer/sanitizer preventing operator errors on Luau snippets (`--!strict`, `DataStore:UpdateAsync()`).
  - `service.py`: Incremental SHA-256 indexing with orphan cleanup, BM25 weighted search (`title`, `heading`, `domain`, `tags`, `content`), citation IDs (`[KB-n]`), and hardware-budget-safe `build_rag_context()`.
- [x] **REST API & Startup Indexing (`backend/app/api/v1/knowledge.py`, `schemas/knowledge.py`, `main.py`):** Added `/stats`, `/documents`, `/documents/{doc_id}`, `/search`, `/reindex`; idempotent auto-indexing runs on FastAPI startup; updated `/api/v1/health` phase to `phase-5-knowledge` and reconciled version to `0.5.0`.
- [x] **Inference RAG Integration (`backend/app/ai/service.py`, `api/v1/inference.py`, `schemas/inference.py`):** Added `use_rag`, `rag_top_k`, and `rag_domain` to `/generate` and `/stream`; injects compact local references capped by active hardware profile (`1200` / `2000` / `3000` chars) and returns `citations` in JSON and SSE `meta` events.
- [x] **Frontend Knowledge Base & Workspace Citations:** Built live `KnowledgePage.tsx` (index stats, domain filter chips, FTS5 search with safe React `<mark>` highlighting, document/chunk viewer, reindex button), added RAG grounding toggle & citation chips in `WorkspacePage.tsx`, and extended `apiClient.ts`.
- [x] **Automated Tests:** Added `backend/tests/test_knowledge.py` (6 comprehensive unit/API/RAG suites), `frontend/tests/KnowledgePage.test.tsx`, plus RAG citation coverage in `WorkspacePage.test.tsx` and Knowledge endpoint checks in `apiClient.test.ts`.

### Phase 6: Specialized AI Modes (Completed — 2026-12-22)
- [x] **8 Specialized Mode Orchestrators (`backend/app/ai/modes.py`):** Distinct system instructions, behavior rules, explicit required output sections, default temperatures, automatic RAG domain mappings, and priority project memory categories for `builder`, `coder`, `debugger`, `architect`, `planner`, `auditor`, `optimizer`, and `chat`. Preserves transparent local open-weight orchestration identity and Studio verification disclaimer.
- [x] **Prompt Orchestration Engine (`backend/app/ai/orchestrator.py`):** Added `ModeOrchestrator`, `get_context_budgets()`, `resolve_rag_domains()`, and `select_project_memories()` ranking project memory by mode priority, query term overlap, and recency within strict hardware-aware character budgets (`low_ram_cpu`: `1200`/`700`, `legacy_cpu`: `2000`/`1200`, larger profiles: `3000`/`2000`).
- [x] **Multi-Domain Mode RAG Filtering (`backend/app/knowledge/service.py`):** Added parameterized `domains` multi-domain filtering plus optional non-duplicate full-corpus fallback (`allow_fallback`) when filtered domains return fewer than requested hits.
- [x] **Inference & API Integration (`backend/app/ai/service.py`, `api/v1/inference.py`, `schemas/inference.py`, `health.py`):** Added `project_id`, `use_memory`, and `rag_domains` request fields; automatic `project_id` inheritance from linked `conversation_id`; enriched `GET /api/v1/inference/modes`; surfaced `project_id`, `rag_domains_used`, `rag_filter_source`, and `memories_used` (`[MEM-n]`) alongside `citations` (`[KB-n]`) in both JSON and SSE `meta` responses; kept honest `provider_unavailable` reporting when offline. Updated `/api/v1/health` phase to `phase-6-modes` and version to `0.6.0`.
- [x] **Frontend AI Workspace Wiring (`apiClient.ts`, `WorkspacePage.tsx`, `navigation.ts`, `layout.css`):** Live mode spec loading (`listAiModes`), display of structured output sections / auto RAG domains / priority memory categories, optional Project Context selector & `[MEM-n]` memory toggle, and transcript rendering for RAG filter badges, `[KB-n]` docs, and `[MEM-n]` memory references.
- [x] **Automated Tests:** Added `backend/tests/test_modes_orchestrator.py` (5 comprehensive suites including offline honesty) and updated `frontend/tests/WorkspacePage.test.tsx`, `apiClient.test.ts`, `App.test.tsx`, `test_knowledge.py`, `test_health.py`, and `test_security_and_hardening.py`.

### Phase 7: Complete Roblox Game Builder (Completed — 2026-12-22)
- [x] **Modular Blueprint & Strict Luau Generator (`backend/app/builder/generator.py`):** 7 genre templates (`obby`, `simulator`, `tycoon`, `rpg`, `arena`, `survival`, `custom`) generating structured multi-file Roblox projects (`ReplicatedStorage`, `ServerScriptService`, `ServerStorage`, `StarterPlayer/StarterPlayerScripts`, `StarterGui`, `docs/`), including GDD, core loop, progression tiers, economy config, RemoteRegistry, SecurityService, DataService (`UpdateAsync` + retries + `BindToClose`), EconomyService (with clean in-memory fallback), ProgressionService, GameplayService, optional NpcService (`PathfindingService`), deterministic `Main.server.luau` bootstrap, client controllers, HUDController, dependency map, remotes manifest JSON, and manual Studio testing checklist. Zero monolithic scripts; all code explicitly labeled `generated_unverified`.
- [x] **Consistency Validator (`backend/app/builder/validator.py`):** Checks normalized path uniqueness, allowed Roblox services, server/client placement boundaries, `--!strict` pragma, monolithic script line count (>250 lines), deprecated `wait`/`spawn`/`delay`, `InvokeClient`, `SetAsync`, client/shared `DataStoreService`, missing/circular dependencies, and `RemoteRegistry` coverage. Supports both generated bundles and saved SQLite `project_files`.
- [x] **Iterative Save, RAG Citations & Optional AI Enrichment (`backend/app/builder/service.py`):** Retrieves `[KB-n]` citations from the local SQLite FTS5 Knowledge Engine, supports iterative non-destructive saves (`overwrite_existing=False` preserves customized files; `selected_paths` regenerates targeted files only), seeds architectural/security/economy `project_memories` for Phase 6 modes, and offers optional local AI enrichment via `InferenceService` (honestly reports `unavailable` when offline without failing deterministic generation).
- [x] **REST API (`backend/app/api/v1/builder.py`, `schemas/builder.py`, `health.py`):** Added `GET /api/v1/builder/genres`, `POST /api/v1/builder/preview`, `POST /api/v1/builder/generate`, and `POST /api/v1/builder/projects/{project_id}/validate`. Updated `/api/v1/health` phase to `phase-7-game-builder` and version to `0.7.0`.
- [x] **Interactive Game Builder UI (`frontend/src/pages/GameBuilderPage.tsx`, `apiClient.ts`, `navigation.ts`, `layout.css`):** Full builder form with genre templates, optional toggles, iterative safe-save mode, target project selector, live validation button, tabbed inspector (GDD & Loop, Files & Tree, Remotes & DataStore, Dependencies & Validation, Studio Checklist & Citations), and honest unverified-in-Studio badges.
- [x] **Automated Tests:** Added `backend/tests/test_builder.py` (11 test cases across all 7 genres, validator failure detection, iterative updates, selective regeneration, offline AI honesty, and online AI mock enrichment) and `frontend/tests/GameBuilderPage.test.tsx`.

### Phase 8: Project Management & Export (Completed — 2026-12-22)
- [x] **File Update/Rename Endpoint (`backend/app/services/project_service.py`, `api/v1/projects.py`, `schemas/projects.py`):** Added `PATCH /api/v1/projects/{project_id}/files/{file_id}` with virtual path normalization, duplicate-path `409 file_path_conflict`, and traversal protection.
- [x] **Rojo-Compatible Streaming ZIP Exporter (`backend/app/services/export_service.py`, `api/v1/projects.py`, `main.py`):** Added `GET /api/v1/projects/{project_id}/export/preview` and streaming `GET /api/v1/projects/{project_id}/export` (`include_memories`, `include_docs`, optional `save_copy` into `exports_dir`). Produces valid `.zip` archives with `default.project.json` (Rojo 7 DataModel tree mapping), `README.md`, `project-manifest.json` (SHA-256 checksums + metadata), optional `MEMORY.md`, `src/<Service>/...` scripts, `docs/...`, Rojo naming hints, and explicit `unverified_in_studio` headers/disclaimer. Exposed export headers in CORS.
- [x] **Full Project Management UI (`frontend/src/pages/ProjectsPage.tsx`):** Added status filter (`all`/`active`/`archived`), search input, inline project editing, archive/restore toggle, two-step delete confirmation, category-filtered and inline-editable project memories, `Open in Editor` navigation wiring via `App.tsx`, and live Export Preview + ZIP Download panel.
- [x] **Virtual Roblox Explorer & Luau Editor (`frontend/src/pages/EditorPage.tsx`, `components/LuauCodeHighlighter.tsx`, `utils/robloxTree.ts`):** Live collapsible Roblox Explorer tree grouped by service with script-type badges (`S`, `LS`, `MS`, `MD`, `JS`), file filter, `+ New File` creation, inline rename/service/type controls, `Ctrl+S` save shortcut, revert/delete, pure-React syntax-highlighted view (Luau/JSON/Markdown), Phase 7 project validation trigger, and one-click ZIP export.
- [x] **Automated Tests:** Added `backend/tests/test_export_and_files.py` (5 integration tests including Phase 7 → Phase 8 ZIP round-trip), `frontend/tests/EditorPage.test.tsx`, expanded `frontend/tests/ProjectsPage.test.tsx` and `frontend/tests/apiClient.test.ts`, and bumped health/version checks to `0.8.0` / `phase-8-project-export`.

### Phase 9: Model Management (Completed — 2026-12-22)
- [x] **Safe Local GGUF Scanner (`backend/app/ai/gguf_manager.py`):** Bounded-depth directory scanner (never scans the whole drive, never downloads, never executes files, skips symlinks). Validates user-supplied paths (rejects `..`, null bytes, control chars), handles missing/non-directory/permission-denied/empty directories gracefully, infers parameter & quantization hints from filenames, and checks file readability.
- [x] **Hardware Detection & Conservative Compatibility Advisor (`backend/app/ai/advisor.py`):** Stdlib-only CPU (`winreg` / `/proc/cpuinfo`), RAM (`detect_host_memory_gb`), and GPU/VRAM (`nvidia-smi` / Windows CIM) detection with safe fallbacks. Estimates approximate weight + KV cache + overhead RAM vs usable OS-reserved budget, defaults GPUs under 4 GB VRAM (such as GTX 660 2 GB or Vega 8 2 GB) to CPU-only (`gpu_layers=0`), supports simulated future RAM/VRAM upgrades without hardcoded caps, and always returns approximate disclaimers.
- [x] **Ollama Connection Test & Setup Guidance (`backend/app/api/v1/models.py`):** `POST /api/v1/models/ollama/test` checks CLI binary presence on PATH (`shutil.which`), probes `/api/tags`, reports latency & installed models, and returns actionable manual setup instructions when offline (never auto-installs Ollama).
- [x] **Per-Mode AI Model Configuration (`backend/app/api/v1/models.py`, `ai/service.py`, `core/validators.py`):** Persists `mode_model_<mode>_provider` and `mode_model_<mode>_model` overrides in SQLite `settings` for all 8 modes (`builder`, `coder`, `debugger`, `architect`, `planner`, `auditor`, `optimizer`, `chat`). Validated provider/model values, live availability flags, single/all reset endpoints, automatic inheritance in `InferenceService.resolve_for_mode()`, and mode-switch pre-selection in `WorkspacePage.tsx` without breaking RAG or project memory.
- [x] **Model Management REST API (`backend/app/api/v1/models.py`, `schemas/models.py`):** Added `/overview`, `/hardware`, `/gguf/scan`, `/gguf/preferred`, `/ollama/test`, `/advisor/estimate`, `/modes`, `/modes/{mode_id}`, and `/modes/reset`. Updated `/api/v1/health` phase to `phase-9-model-management` and reconciled version to `0.9.0`.
- [x] **Polished Model Manager UI (`frontend/src/pages/ModelsPage.tsx`):** Tabbed IDE view covering **Model Library**, **GGUF Scanner**, **Ollama Status**, **Hardware Advisor** (with future RAM/VRAM upgrade simulator), and **Per-Mode Models** (8-mode matrix with availability/compatibility pills and reset controls).
- [x] **Automated Tests:** Added `backend/tests/test_model_management.py` (4 suites covering GGUF scanning, errors, traversal, hardware advisor, upgrade simulation, Ollama online/offline, and per-mode overrides), `frontend/tests/ModelsPage.test.tsx`, and expanded `frontend/tests/apiClient.test.ts`.

### Phase 10: Roblox Studio Integration (Completed — 2026-12-22; In-Studio Runtime Test Pending)
- [x] **Authorized Local Studio Bridge (`backend/app/studio/bridge.py`, `api/v1/studio.py`, `schemas/studio.py`):** Localhost-only pairing bridge (`127.0.0.1` / `::1`; remote IPs rejected with `403`). Generates cryptographically random pairing tokens only on explicit user action, authenticates Studio plugin calls with constant-time `hmac.compare_digest` (`X-Studio-Token`), supports connect/heartbeat/disconnect/reconnect, revokes tokens immediately on Disconnect, and never exposes raw tokens in `/status` or arbitrary filesystem paths.
- [x] **Safe Project Synchronization & Conflict Handling:** Compares project files against Studio SHA-256 hash snapshots (`create`, `update`, `unchanged`, `conflict`, `studio_only`). Preserves `studio_only` files (never auto-deletes), requires explicit `user_approved=true` before returning file contents, supports per-file selection and conflict resolution (`skip`, `keep_studio`, `overwrite_studio`), and never auto-executes scripts.
- [x] **Enhanced Static Luau Validator (`backend/app/studio/luau_validator.py`):** Extends Phase 7 rules with string/comment-aware syntax delimiter checks, block-balance heuristic, `require(...)` module resolution, `RemoteRegistry`/`REMOTES_MANIFEST.json` reference cross-checks, and client/server service/method boundary checks (`DataStoreService` / `FireAllClients` on client, `UserInputService` on server). Explicitly labels reports `check_kind: "automated_static_check"` and `studio_execution_verified: false`.
- [x] **Companion Roblox Studio Plugin (`backend/app/studio/plugin_source.py`):** Generates downloadable `--!strict` `IANKHIM_ULTRA_StudioBridge.lua` using official `DockWidgetPluginGui`, `HttpService:RequestAsync`, and `ChangeHistoryService` undo waypoints with explicit Connect, Disconnect, Preview, and Safe Sync controls.
- [x] **Studio Bridge UI (`frontend/src/pages/StudioPage.tsx`, `apiClient.ts`, `navigation.ts`, `Icons.tsx`, `App.tsx`):** Added dedicated `Studio Bridge` module with **Bridge & Setup**, **Sync Preview** (checkbox approval + conflict resolution dropdowns), and **Luau Validator** tabs, transparently displaying `Studio Execution: Unverified`.
- [x] **Automated Tests:** Added `backend/tests/test_studio_integration.py` (4 suites covering lifecycle, token revocation, reconnect, localhost `403`, conflict handling, approval gate, traversal rejection, and static Luau validator), `frontend/tests/StudioPage.test.tsx`, and Phase 10 `apiClient.test.ts` coverage.

---

## 3. Verification & Test Status (2026-12-22)

| Check | Status | Notes |
|---|---|---|
| `scripts/verify-foundation.ps1` | **Passed (119 passed, 0 failed, 0 skipped)** | Structural checks + `backend/.venv` `pytest` + `vitest` + `tsc -b && vite build` |
| Backend `pytest` (`backend/.venv`) | **Passed (76 passed, 1 warning)** | Includes Phase 1–10 + hardening/security tests (24.96s). 1 benign `StarletteDeprecationWarning`. |
| Frontend `vitest` (`npm.cmd test`) | **Passed (10 files, 20/20 tests)** | Includes `StudioPage.test.tsx` and Phase 10 API client tests |
| Frontend `tsc -b && vite build` | **Passed** | Built cleanly (`dist/assets/index-oXCEb_9W.js` 274.11 kB / 77.80 kB gzip) |
| Live Roblox Studio / Rojo execution test | **Not Tested (Not Installed)** | Neither `RobloxStudioBeta.exe` nor `rojo` is installed on this workstation |
| Live hardware detection (`detect_hardware()`) | **Verified** | Ryzen 3 3200G (4 logical), 5.9 GB usable RAM (1.2 GB avail), Vega 8 (2.0 GB VRAM), Windows 10 |
| Secret & generated-file scan | **Passed** | Zero secret patterns, model files, or forbidden artifacts |

---

## 4. Usage Guides (Phases 9–10)

- **Configure a GGUF Directory:** Open **Model Manager → GGUF Scanner**, enter a single folder path (e.g., `data/models` or `D:\Models\GGUF`), and click **Save & Scan**. Click **Set Preferred** on any readable `.gguf` file. Parent-traversal (`..`) paths are rejected.
- **Connect Ollama:** Install and start Ollama manually (default `http://127.0.0.1:11434`), open **Model Manager → Ollama Status**, and click **Test Connection**. Pull compact models manually (e.g., `ollama pull qwen2.5-coder:1.5b` or `qwen2.5-coder:3b`).
- **Per-Mode Model Settings:** Open **Model Manager → Per-Mode Models**, select a provider/model override for any of the 8 modes (or leave blank to inherit the global default), and click **Save Mode Settings**. Use **Reset** or **Reset All Modes** to revert.
- **Connect Roblox Studio Bridge:** Open **Studio Bridge → Bridge & Setup**, click **Enable Local Bridge**, download `IANKHIM_ULTRA_StudioBridge.lua`, install it in your Roblox Studio Plugins folder, allow HTTP requests to `http://127.0.0.1:8000` when prompted, paste the pairing token, and click **Connect → Preview Changes → Sync Approved Files**.

---

## 5. Known Issues & Remaining Items (2026-12-22)

1. **Live Roblox Studio Test Not Run:** `RobloxStudioBeta.exe` and `rojo` are not installed on this workstation; companion plugin execution and real-place sync remain unverified in Studio.
2. **Plugin Snapshot Hash Collection:** The generated Studio plugin's `collectStudioSnapshots()` currently returns an empty table (users can safely review `create`/`update` actions via preview); full in-Studio SHA-256 hashing requires adding a pure-Luau SHA-256 helper or reading Studio baselines when testing in Studio.
3. **No AI Runtime / Model Installed Yet:** Ollama, `llama-server`, and `.gguf` models are not installed on this PC. Live generation awaits user approval & manual installation.
4. **`llama.cpp` Runtime Execution:** `LlamaCppProvider` discovers and validates local `.gguf` files read-only; live `llama-server` generation is not yet enabled (switch provider to `ollama` for live inference).
5. **Hardware Compatibility Estimates Are Approximate:** Based on parameter count/file size, quantization, context window, and OS RAM reserve. Windows WMI `AdapterRAM` can cap at ~4 GB for newer GPUs; `nvidia-smi` is preferred when available.
6. **Split Python 3.15.3 Host Install:** Benign prefix warning inside `backend/.venv`; `python` on PATH still hits WindowsApps stub (worked around cleanly in `verify-foundation.ps1`).
7. **Minor Documentation Drift:** `README.md` still summarizes Phase 1 quickstart.
8. **Phase 11–12 Capabilities (Not Started):** Profiling/E2E (Phase 11), Deployment (Phase 12).

---

## 6. Next Priority

Awaiting user approval before starting **Phase 11: Testing & Optimization** (E2E tests, RAG relevance benchmarks, latency/memory profiling, bundle optimization).
