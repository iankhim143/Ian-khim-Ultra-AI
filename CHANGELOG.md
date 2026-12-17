# CHANGELOG — IANKHIM ULTRA

All notable changes to this project will be documented in this file.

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
