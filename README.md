# IANKHIM ULTRA

> **Your Roblox Development Intelligence**

An independent, self-hosted AI development platform dedicated to Roblox game creation, Luau scripting, multiplayer system architecture, debugging, auditing, optimization, and Studio-ready project export — without relying on paid third-party AI APIs.

## Current Status

- **Phase 1 (Project Foundation & Architecture):** Implemented.
- **Next Milestone:** Install Python 3.11+ & Node.js 20+ (if not yet present), verify Phase 1 tests/build, then begin **Phase 2: Frontend & Dashboard**.

See [ARCHITECTURE.md](ARCHITECTURE.md), [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md), and [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for full details.

## Hardware Profile & AI Philosophy

Built to run reliably on modest local hardware (**Intel Core i3-2100**, **12 GB RAM**, **GTX 660 2 GB VRAM**, **SSD**, **Windows**) as well as a dedicated self-hosted server:
- Prioritizes **CPU inference** with small quantized **GGUF** models (`Ollama` or `llama.cpp`).
- Uses **local Roblox/Luau RAG** rather than external cloud APIs.
- Generates **modular Luau scripts** organized by Roblox Studio services.

## Prerequisites (for running & Phase 2+)

1. **Python 3.11+**
2. **Node.js 20 LTS+**
3. **Git** (recommended for version history)
4. **Ollama** or **llama.cpp** (required starting in Phase 4)

## Phase 1 Quickstart

### 1. Environment Configuration
Copy `.env.example` to `.env` at the repository root (and optionally `frontend/.env.example` to `frontend/.env`).

### 2. Backend (FastAPI)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend (React + Vite + TypeScript)
```powershell
cd frontend
npm install
npm run dev
```

### 4. Foundation Verification (Windows PowerShell)
```powershell
.\scripts\verify-foundation.ps1
```
