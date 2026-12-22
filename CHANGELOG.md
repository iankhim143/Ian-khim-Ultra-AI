# CHANGELOG — IANKHIM ULTRA

All notable changes to this project will be documented in this file.

## [0.10.0-phase10] - 2026-12-22

### Added
- Implemented authorized localhost-only Roblox Studio Bridge (`backend/app/studio/bridge.py`, `backend/app/api/v1/studio.py`, `backend/app/schemas/studio.py`): explicit user-controlled enable/disconnect, cryptographically random pairing tokens validated via constant-time `hmac.compare_digest` (`X-Studio-Token`), connect/heartbeat/disconnect lifecycle, non-localhost `403` guard, and zero exposure of raw tokens in status endpoints.
- Added safe project synchronization engine with SHA-256 snapshot diffing (`create`, `update`, `unchanged`, `conflict`, `studio_only`), explicit `user_approved=true` gate, per-file approval selection, conflict resolution (`skip`, `keep_studio`, `overwrite_studio`), `studio_only` preservation, and no automatic script execution.
- Added enhanced static Luau validator (`backend/app/studio/luau_validator.py`): string/comment-aware delimiter syntax checks, block-balance heuristic, `require(...)` module resolution, `RemoteRegistry`/`REMOTES_MANIFEST.json` reference cross-checks, and client/server service & method boundary checks, explicitly labeled `automated_static_check` (`studio_execution_verified: false`).
- Added downloadable companion Roblox Studio plugin source (`backend/app/studio/plugin_source.py` → `IANKHIM_ULTRA_StudioBridge.lua`) using `DockWidgetPluginGui`, `HttpService:RequestAsync`, and `ChangeHistoryService` undo waypoints.
- Built `frontend/src/pages/StudioPage.tsx` (Bridge & Setup, Sync Preview, Luau Validator tabs), extended `apiClient.ts`, added `Studio Bridge` navigation item & icon, and wired active project selection in `App.tsx`.
- Added `backend/tests/test_studio_integration.py` (lifecycle, auth, disconnect/reconnect, conflicts, approval gate, localhost `403`, path traversal, static validator) and `frontend/tests/StudioPage.test.tsx`.

### Changed / Fixed
- Reconciled platform version to `0.10.0` and updated `/api/v1/health` phase to `phase-10-studio-integration`.
- Updated `scripts/verify-foundation.ps1`, `App.test.tsx`, `apiClient.test.ts`, `test_health.py`, and `test_security_and_hardening.py`.

### Verified
- `scripts/verify-foundation.ps1`: **119 passed, 0 failed, 0 skipped**.
- Backend `pytest`: **76 passed, 1 warning** (24.96s); Frontend `vitest`: **10 files, 20/20 passed**; `tsc -b && vite build`: **passed**.
- Live Roblox Studio / Rojo execution test: **not executed** (neither `RobloxStudioBeta.exe` nor `rojo` is installed on this workstation).

## [0.9.0-phase9] - 2026-12-22

### Added
- Implemented safe local GGUF directory management (`backend/app/ai/gguf_manager.py`): bounded-depth scanning, path validation rejecting `..`/null/control chars, symlink skipping, readability probing, filename parameter/quantization hints, and graceful missing/inaccessible/empty folder handling.
- Implemented hardware detection and conservative compatibility advisor (`backend/app/ai/advisor.py`): stdlib CPU/RAM/GPU/VRAM probing (`winreg`, `/proc/cpuinfo`, `nvidia-smi`/Windows CIM fallback), RAM footprint estimation (weights + KV cache + OS overhead), CPU-only recommendation for GPUs under 4 GB VRAM, upgrade simulation overrides, conservative catalog suggestions, and approximate disclaimers.
- Added Phase 9 Model Management REST API (`backend/app/api/v1/models.py`, `backend/app/schemas/models.py`): `/overview`, `/hardware`, `/gguf/scan`, `/gguf/preferred`, `/ollama/test` (with CLI binary detection & setup instructions), `/advisor/estimate`, `/modes`, `/modes/{mode_id}`, and `/modes/reset`.
- Wired per-mode provider/model overrides (`mode_model_<mode>_provider`, `mode_model_<mode>_model`) and `gguf_models_dir` / `preferred_gguf_model` validation into `backend/app/core/validators.py` and `InferenceService.resolve_for_mode()`.
- Built tabbed `frontend/src/pages/ModelsPage.tsx` (Model Library, GGUF Scanner, Ollama Status, Hardware Advisor, Per-Mode Models), extended `apiClient.ts`, and updated `WorkspacePage.tsx` to pre-select configured per-mode models when switching modes.
- Added `backend/tests/test_model_management.py`, `frontend/tests/ModelsPage.test.tsx`, and Phase 9 assertions in `frontend/tests/apiClient.test.ts`.

### Changed / Fixed
- Reconciled platform version to `0.9.0` and updated `/api/v1/health` phase to `phase-9-model-management`.
- Updated `scripts/verify-foundation.ps1` and marked `Model Manager` navigation item as `Live`.

### Verified
- `scripts/verify-foundation.ps1`: **110 passed, 0 failed, 0 skipped**.
- Backend `pytest`: **72 passed, 1 warning** (21.41s); Frontend `vitest`: **9 files, 18/18 passed**; `tsc -b && vite build`: **passed**.
- Live `detect_hardware()` confirmed: `AMD Ryzen 3 3200G with Radeon Vega Graphics` (4 logical cores), `5.9 GB` usable RAM (`1.2 GB` avail), `AMD Radeon(TM) Vega 8 Graphics` (`2.0 GB` VRAM), `Windows 10`.

## [0.8.0-phase8] - 2026-12-22

### Added
- Added `PATCH /api/v1/projects/{project_id}/files/{file_id}` in `backend/app/services/project_service.py` and `api/v1/projects.py` supporting content updates, virtual path renaming, duplicate-path `409 file_path_conflict`, and path-traversal validation.
- Added Rojo-compatible streaming ZIP exporter (`backend/app/services/export_service.py`) plus `GET /api/v1/projects/{project_id}/export/preview` and `GET /api/v1/projects/{project_id}/export` (`include_memories`, `include_docs`, `save_copy`). Generates valid `.zip` archives with `default.project.json`, `README.md`, `project-manifest.json` (SHA-256 checksums), optional `MEMORY.md`, `src/<Service>/...`, `docs/...`, Rojo naming hints, and `unverified_in_studio` headers/disclaimer.
- Added `frontend/src/utils/robloxTree.ts` (virtual Roblox Explorer tree builder + browser download helper) and `frontend/src/components/LuauCodeHighlighter.tsx` (pure-React syntax highlighter for Luau, JSON, and Markdown).
- Built live `frontend/src/pages/EditorPage.tsx` (collapsible Roblox Explorer tree, filter, `+ New File`, edit/rename/service/type controls, `Ctrl+S` save, revert/delete, Highlighted view, Phase 7 validation trigger, and ZIP export).
- Upgraded `frontend/src/pages/ProjectsPage.tsx` with status filters, search, inline project edit, archive/restore toggle, two-step delete confirmation, category-filtered & inline-editable memories, `Open in Editor` navigation, and live Export Preview + ZIP Download.
- Added `backend/tests/test_export_and_files.py`, `frontend/tests/EditorPage.test.tsx`, and expanded `frontend/tests/ProjectsPage.test.tsx` and `frontend/tests/apiClient.test.ts`.

### Changed / Fixed
- Added CORS `expose_headers` in `backend/app/main.py` for `Content-Disposition`, `X-Export-Archive-Name`, `X-Export-File-Count`, and `X-Verification-Status`.
- Wired active project selection across `ProjectsPage` and `EditorPage` in `frontend/src/App.tsx`; updated `Code Viewer & Editor` nav status to `live`.
- Updated `/api/v1/health` phase to `phase-8-project-export`, reconciled versions to `0.8.0`, collapsed `.editor-meta-grid` on mobile viewports, and updated `scripts/verify-foundation.ps1`.

### Verified
- `scripts/verify-foundation.ps1`: **103 passed, 0 failed, 0 skipped**.
- Backend `pytest`: **68 passed, 1 warning** (6.79s); Frontend `vitest`: **8 files, 16/16 passed**; `tsc -b && vite build`: **passed**.

## [0.7.0-phase7] - 2026-12-22

### Added
- Implemented modular Roblox Game Builder backend (`backend/app/builder/`): `generator.py` (7 genre templates producing GDD, folder tree, Remote contracts, DataStore schema, strict `--!strict` Luau services/controllers, dependency map, remotes manifest JSON, and manual Studio testing checklist), `validator.py` (placement, `--!strict`, monolithic-script, deprecated API, security, dependency/cycle, and manifest checks), and `service.py` (local FTS5 `[KB-n]` citations, iterative non-destructive saving with `overwrite_existing`/`selected_paths`, seeded `project_memories`, and optional local AI enrichment with honest offline fallback).
- Added Phase 7 REST endpoints (`backend/app/api/v1/builder.py`, `schemas/builder.py`): `GET /api/v1/builder/genres`, `POST /api/v1/builder/preview`, `POST /api/v1/builder/generate`, and `POST /api/v1/builder/projects/{project_id}/validate`.
- Built interactive `frontend/src/pages/GameBuilderPage.tsx` with tabbed inspector (GDD & Loop, Files & Tree, Remotes & DataStore, Dependencies & Validation, Studio Checklist & Citations), iterative save controls, project validation trigger, and honest unverified-in-Studio badges.
- Extended `frontend/src/services/apiClient.ts` with typed builder endpoints and added `backend/tests/test_builder.py` and `frontend/tests/GameBuilderPage.test.tsx`.

### Changed / Fixed
- Caught and fixed `GameBuilderService._maybe_enrich_with_local_ai()` to catch `(ProviderUnavailableError, ModelNotFoundError, ProviderTimeoutError, InferenceError)` explicitly since all inherit from `PlatformError` (ensuring offline AI enrichment falls back cleanly without HTTP 503).
- Updated `EconomyService` in-memory mode (`include_datastore=False`) to emit `InitPlayer` and `PlayerRemoving` cleanup.
- Updated `/api/v1/health` phase to `phase-7-game-builder`, reconciled versions to `0.7.0`, and updated `scripts/verify-foundation.ps1`.

### Verified
- `scripts/verify-foundation.ps1`: **97 passed, 0 failed, 0 skipped**.
- Backend `pytest`: **63 passed, 1 warning** (5.04s); Frontend `vitest`: **7 files, 14/14 passed**; `tsc -b && vite build`: **passed**.

## [0.6.0-phase6] - 2026-12-22

### Added
- Upgraded all 8 specialized Roblox AI modes in `backend/app/ai/modes.py` (`builder`, `coder`, `debugger`, `architect`, `planner`, `auditor`, `optimizer`, `chat`) with distinct system instructions, behavioral guardrails, explicit `output_sections`, `rag_domains`, `preferred_memory_categories`, and `rag_top_k_default`.
- Added `backend/app/ai/orchestrator.py` (`ModeOrchestrator`, `get_context_budgets()`, `resolve_rag_domains()`, `select_project_memories()`) integrating hardware-aware RAG and project memory budgets (`low_ram_cpu`, `legacy_cpu`, `modern_cpu`+), mode-priority memory ranking with query term overlap, and `[MEM-n]` reference citations.
- Added parameterized multi-domain filtering (`domains`) and optional non-duplicate full-corpus fallback (`allow_fallback`) to `KnowledgeService.search()` and `build_rag_context()`.
- Added `project_id`, `use_memory`, and `rag_domains` to `GenerateRequest`; automatic `project_id` inheritance from linked `conversation_id`; enriched `GET /api/v1/inference/modes`; and surfaced `project_id`, `rag_domains_used`, `rag_filter_source`, and `memories_used` in JSON and SSE `meta` responses.
- Upgraded `frontend/src/pages/WorkspacePage.tsx` and `apiClient.ts` with live mode specs (`listAiModes`), structured output checklist, auto RAG domain badges, Project Context selector, `[MEM-n]` memory toggle, and transcript chips for RAG filters, docs, and memory references.
- Added `backend/tests/test_modes_orchestrator.py` (5 comprehensive suites including honest offline provider reporting) and expanded `frontend/tests/WorkspacePage.test.tsx` and `apiClient.test.ts`.

### Changed
- Updated `/api/v1/health` phase to `phase-6-modes` and reconciled version strings to `0.6.0`.
- Updated `scripts/verify-foundation.ps1` to validate Phase 6 orchestrator modules and tests.

### Verified
- `scripts/verify-foundation.ps1`: **88 passed, 0 failed, 0 skipped**.
- Backend `pytest`: **52 passed, 1 warning** (4.61s); Frontend `vitest`: **6 files, 13/13 passed**; `tsc -b && vite build`: **passed**.

## [0.5.0-phase5] - 2026-12-22

### Added
- Curated 11 offline Roblox & Luau Markdown documents under `knowledge/` covering `services`, `luau` (`--!strict`), `architecture`, `datastore`, `remotes`, `ui`, `physics`, `npcs`, `multiplayer`, `security`, and `performance`.
- Added SQLite migration `002_knowledge_fts5` creating `knowledge_documents`, `knowledge_chunks`, and `knowledge_chunks_fts` virtual table (`porter unicode61`).
- Added `backend/app/knowledge/` (`chunker.py`, `query.py`, `service.py`) providing stdlib frontmatter parsing, heading-aware chunking, syntax-safe FTS5 query sanitization, incremental SHA-256 indexing with orphan cleanup, BM25 weighted search, citation IDs (`[KB-n]`), and hardware-budget-safe RAG context assembly.
- Added Knowledge REST API (`backend/app/api/v1/knowledge.py`, `backend/app/schemas/knowledge.py`): `/stats`, `/documents`, `/documents/{doc_id}`, `/search`, `/reindex`, and idempotent auto-indexing during FastAPI startup.
- Integrated optional RAG grounding (`use_rag`, `rag_top_k`, `rag_domain`) and `citations` output into `InferenceService`, `/api/v1/inference/generate`, and SSE `meta` events in `/api/v1/inference/stream`.
- Built live `KnowledgePage.tsx` (stats, domain filter chips, FTS5 search with safe React `<mark>` highlighting, document/chunk viewer, reindex trigger), added RAG toggle & citation chips to `WorkspacePage.tsx`, and extended `apiClient.ts`.
- Added `backend/tests/test_knowledge.py`, `frontend/tests/KnowledgePage.test.tsx`, plus RAG citation and Knowledge API assertions in `WorkspacePage.test.tsx` and `apiClient.test.ts`.

### Changed
- Reconciled platform version to `0.5.0` across backend, frontend, and tests; updated `/api/v1/health` phase to `phase-5-knowledge`.
- Updated `scripts/verify-foundation.ps1` to validate Phase 5 Knowledge Engine files and tests.

### Verified
- `scripts/verify-foundation.ps1`: **85 passed, 0 failed, 0 skipped**.
- Backend `pytest`: **47 passed, 1 warning** (3.95s); Frontend `vitest`: **6 files, 13/13 passed**; `tsc -b && vite build`: **passed**.

## [0.4.1-hardening] - 2026-12-22

### Added
- Added `backend/app/core/security.py` (`ServerAccessTokenMiddleware`) enforcing `SERVER_ACCESS_TOKEN` in `server` mode via constant-time `hmac.compare_digest` (`Authorization: Bearer` or `X-Access-Token`). Logs a warning when `server` mode runs without a configured token.
- Added strict setting value validation (`validate_setting_value`) in `backend/app/core/validators.py` and wired into `SettingsService.upsert_many()`.
- Added read-only local `.gguf` discovery (`scan_local_gguf_models`) in `backend/app/ai/providers/llamacpp.py` wired through `registry.py` and `service.py` (never loads or downloads models).
- Completed missing typed wrappers in `frontend/src/services/apiClient.ts` (`updateProject`, `listProjectFiles`, `upsertProjectFile`, `deleteProjectFile`, `updateProjectMemory`, `listConversations`, `createConversation`, `getConversation`, `updateConversation`, `deleteConversation`, `addMessage`, `deleteSetting`).
- Added `backend/tests/test_security_and_hardening.py` (17 cases) and expanded `frontend/tests/apiClient.test.ts` for all new wrappers.

### Changed / Fixed
- Replaced `conn.executescript()` in `DatabaseManager.initialize()` with `split_sql_statements()` inside explicit `BEGIN IMMEDIATE` transactions; set persistent `PRAGMA journal_mode = WAL;` once during initialization instead of per connection.
- Synced `/api/v1/system/info` with persisted SQLite preferences via `InferenceService.resolve_config()`.
- Updated `SettingsPage.tsx` to surface online load errors, use `AbortController`, and refresh runtime telemetry after saving; added `AbortController` to `ProjectsPage.tsx` `loadProjects`.
- Reconciled version strings to `0.4.0` across `config.py`, `pyproject.toml`, `.env.example`, `package.json`, `package-lock.json`, `StatusBar.tsx`, and `App.test.tsx`; cleaned up stale Phase 1/2/3 labels in `TopBar.tsx`, `DashboardPage.tsx`, and `ModulePages.tsx`.
- Updated `scripts/verify-foundation.ps1` to auto-detect `backend/.venv/Scripts/python.exe` so pytest executes directly.

### Verified
- `scripts/verify-foundation.ps1`: **76 passed, 0 failed, 0 skipped**.
- Backend `pytest`: **41 passed, 1 warning** (3.27s); Frontend `vitest`: **5 files, 11/11 passed**; `tsc -b && vite build`: **passed**.

## [0.4.0-phase4] - 2026-12-22

### Added
- Implemented provider-independent local AI inference layer (`backend/app/ai/`): `InferenceProvider` ABC, typed contracts, structured exceptions (`ProviderUnavailableError`, `ModelNotFoundError`, `ProviderTimeoutError`, `InferenceError`), provider factory (`registry.py`), and `InferenceService` merging `.env` defaults with validated SQLite overrides.
- Added `OllamaProvider` (`backend/app/ai/providers/ollama.py`) supporting `/api/tags`, `/api/chat` generate & NDJSON streaming, `:latest` tag normalization, CPU-safe defaults, and clear offline/missing-model errors. Never auto-downloads (`pull`) or auto-loads models on startup.
- Added honest `LlamaCppProvider` placeholder stub (`backend/app/ai/providers/llamacpp.py`) preserving extensibility for Phase 9.
- Added configurable hardware profile registry (`backend/app/ai/hardware.py`) with `low_ram_cpu`, `legacy_cpu` (default), `modern_cpu` (Ryzen 5), `workstation_high` (Ryzen 7), and `custom`, plus stdlib host RAM detection.
- Added modular 8-mode Roblox prompt registry (`backend/app/ai/modes.py`) with honest local-orchestration identity and `--!strict` Luau conventions.
- Added Phase 4 REST/SSE endpoints (`backend/app/api/v1/inference.py`, `backend/app/schemas/inference.py`): `/status`, `/models`, `/profiles`, `/modes`, `/generate`, `/stream`. Updated `/api/v1/health` phase to `phase-4-inference`.
- Connected frontend: extended `apiClient.ts` with typed inference methods and SSE parser, added `useInferenceStatus.ts`, implemented live `WorkspacePage.tsx`, upgraded `ModelsPage` with installed model table & manual `ollama pull` guidance, and added `hardware_profile` / `ollama_base_url` / `inference_max_tokens` to `SettingsPage.tsx`.
- Added mocked automated tests requiring zero downloaded models: `backend/tests/test_inference.py` and `frontend/tests/WorkspacePage.test.tsx`.

### Verified
- Backend `pytest`: **24 passed, 1 warning** (1.94s).
- Frontend `vitest`: **5 files, 10/10 passed**; `tsc -b && vite build`: **passed**.
- `scripts/verify-foundation.ps1`: **75 passed, 0 failed, 1 skipped**.

## [Verification] - 2026-12-22

### Environment & Runtime Verification
- Verified installed runtimes: Git `2.56.1.windows.2`, Python `3.15.3` (split across `C:\Python315` and `AppData\Local\Programs\Python\Python315`), Node.js `v26.15.1`, npm `11.21.3` (`npm.cmd`).
- Verified Python `3.15.3` binary wheel compatibility (`--only-binary=:all:`) for all `backend/requirements.txt` packages (`fastapi 0.168.4`, `uvicorn 0.58.0`, `pydantic 2.14.4`, `pydantic-core 2.50.5 cp315`, `pydantic-settings 2.16.4`, `httpx 0.29.0`, `pytest 8.4.2`, etc.).
- Created `backend/.venv/` and installed backend dependencies; installed frontend dependencies (`frontend/node_modules/`, generated `frontend/package-lock.json`).
- Executed `pytest` (**17 passed, 1 warning**), `vitest` (**4 files, 8/8 passed** after fix), `tsc -b && vite build` (**passed** after fix), and live FastAPI + SQLite WAL + CORS + Vite HTTP smoke tests (all CRUD routes, path-traversal 400, secret-key 400, cascade deletes, rotating log output).

### Fixed (Verified Small Defects)
- Added `frontend/src/vite-env.d.ts` (`/// <reference types="vite/client" />`) to fix `tsc -b` error `TS2339: Property 'env' does not exist on type 'ImportMeta'`.
- Scoped `frontend/tests/App.test.tsx` assertion (`within(screen.getByRole("main"))`) to fix duplicate `/qwen2\.5-coder:3b/` match between `DashboardPage` and `StatusBar`.
- Added `.btn-primary:disabled` styling in `frontend/src/styles/layout.css` so disabled submit buttons appear disabled.
- Removed `setSelectedId` side effect from inside `setProjects`'s state updater callback in `frontend/src/pages/ProjectsPage.tsx`.

## [Audit] - 2026-12-22

### Verified Findings (No Code Changes)
- Completed full read-only audit of backend, frontend, database layer, knowledge base, scripts, documentation, and host environment.
- Executed `scripts/verify-foundation.ps1`: **73 passed, 0 failed, 2 skipped** (`pytest` and `vitest`/`vite build` remain blocked because Python 3.11+, Node.js 20+, and Git are not installed on this host).
- Identified hardware mismatch on current audit host: AMD Ryzen 3 3200G (4C/4T), 8 GB DDR4-2667 (**5.9 GB usable RAM** after ~2 GB Vega 8 iGPU reservation) vs documented i3-2100 / 12 GB RAM target.
- Documented verified code/contract gaps: unenforced `SERVER_ACCESS_TOKEN`, SQLite settings decoupled from `.env` config, missing `apiClient.ts` wrappers for `project_files`/`conversations`/`messages`/`PATCH`/`deleteSetting`, minor React/CSS issues (`ProjectsPage` state updater, `.btn-primary:disabled`, silent settings load error), `executescript()` implicit commit in `DatabaseManager.initialize()`, version/doc drift, and empty `knowledge/` corpus.
- Updated `PROJECT_PROGRESS.md`, `DEVELOPMENT_ROADMAP.md`, and `ARCHITECTURE.md` to reflect verified audit findings.

## [0.3.0-phase3] - 2026-12-17

### Added
- Implemented SQLite persistence layer (`backend/app/db/connection.py`, `migrations.py`, `dependencies.py`) with WAL mode, foreign keys, and idempotent startup migrations for `projects`, `project_files`, `project_memories`, `conversations`, `messages`, and `settings`.
- Added domain validators (`backend/app/core/validators.py`) for project file path-traversal protection and setting secret-key rejection, plus `NotFoundError`, `ConflictError`, and `ValidationDomainError` in `exceptions.py`.
- Added Phase 3 schemas, services, and REST API v1 endpoints (`/api/v1/projects`, `/api/v1/conversations`, `/api/v1/settings`) and `database_ready` status in `/api/v1/system/info`.
- Wired `ProjectsPage.tsx` and `SettingsPage.tsx` in the frontend to live SQLite endpoints and added `ProjectsPage.test.tsx`.
- Added `pytest` integration tests (`conftest.py`, `test_database.py`, `test_projects_api.py`, `test_conversations_settings_api.py`).

### Verified
- Executed `scripts/verify-foundation.ps1`: 73 checks passed, 0 failed, 2 runtime suites skipped (`pytest`, `vitest`/`vite build`).

### Known Limitations
- `pytest`, `vitest`, and `npm run build` remain unexecuted because Python 3.11+, Node.js 20+, and Git are not installed on the host machine.

## [0.2.0-phase2] - 2026-12-17

### Added
- Implemented Phase 2 dark developer IDE-style frontend shell (`Sidebar`, `TopBar`, `StatusBar`, `ModuleNotice`, `Icons`, `useBackendStatus` hook, and responsive `tokens.css` / `layout.css`).
- Added live-wired `DashboardPage` and structured module views (`WorkspacePage`, `GameBuilderPage`, `ProjectsPage`, `EditorPage`, `KnowledgePage`, `ModelsPage`, `SettingsPage`) covering all 8 IANKHIM ULTRA modules with honest disabled/phase-gated controls where Phases 3–9 are not yet built.
- Added `vitest` configuration and component/API tests (`frontend/vitest.config.ts`, `frontend/tests/setup.ts`, `frontend/tests/apiClient.test.ts`, `frontend/tests/App.test.tsx`).
- Extended `scripts/verify-foundation.ps1` to validate Phase 2 files and module navigation definitions.

### Verified
- Executed `scripts/verify-foundation.ps1`: 52 checks passed, 0 failed, 2 runtime suites skipped (`pytest`, `vitest`/`vite build`).

### Known Limitations
- `pytest`, `vitest`, and `npm run build` remain unexecuted because Python 3.11+, Node.js 20+, and Git are not installed on the host machine.

## [0.1.0-phase1] - 2026-12-17

### Added
- Audited empty workspace (`c:\Users\user\Desktop\Ian khim Ultra`) and documented host hardware/runtime baseline.
- Created core project documentation: `ARCHITECTURE.md`, `DEVELOPMENT_ROADMAP.md`, `PROJECT_PROGRESS.md`, `CHANGELOG.md`, `README.md`.
- Added `.gitignore`, `.env.example`, and `frontend/.env.example` supporting `local` and `server` deployment modes with zero secrets in frontend code.
- Created Python FastAPI backend foundation (`backend/app/`) with typed settings, structured rotating logging, unified JSON error handling, `/api/v1/health`, `/api/v1/system/info`, and `pytest` unit/API tests (`backend/tests/`).
- Created React + TypeScript + Vite frontend foundation (`frontend/src/`) with dark developer CSS design tokens, typed API client, and Phase 1 backend health verification shell.
- Created `knowledge/`, `data/`, `exports/` workspace directories and `scripts/verify-foundation.ps1`.

### Verified
- Executed `scripts/verify-foundation.ps1`: 37 structural, configuration, security-boundary, and JSON manifest checks passed; 0 failed; 2 runtime suites skipped (`pytest`, `vitest`/`vite build`).

### Known Limitations
- `pytest` and `npm run build` / `vitest` could not run yet because Python, Node.js, and Git are not currently installed on the host machine.
