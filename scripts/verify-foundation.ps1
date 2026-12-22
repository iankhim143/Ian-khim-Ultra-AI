<#
.SYNOPSIS
    Automated Phase 1 Foundation Verification for IANKHIM ULTRA.
.DESCRIPTION
    Validates required directory structure, documentation, configuration hygiene,
    JSON manifest parsing, frontend/backend API contract alignment, and runs
    pytest / npm checks if Python and Node.js are available on PATH.
#>

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Passed = 0
$Failed = 0
$Skipped = 0

function Assert-Check {
    param(
        [string]$Name,
        [scriptblock]$Condition
    )
    try {
        $result = & $Condition
        if ($result) {
            Write-Host "[PASS] $Name" -ForegroundColor Green
            $script:Passed++
        } else {
            Write-Host "[FAIL] $Name" -ForegroundColor Red
            $script:Failed++
        }
    } catch {
        Write-Host "[FAIL] $Name -> $($_.Exception.Message)" -ForegroundColor Red
        $script:Failed++
    }
}

Write-Host "=== IANKHIM ULTRA - Foundation & Phase 10 Verification ===" -ForegroundColor Cyan
Write-Host "Workspace: $Root"

$requiredFiles = @(
    "ARCHITECTURE.md",
    "DEVELOPMENT_ROADMAP.md",
    "PROJECT_PROGRESS.md",
    "CHANGELOG.md",
    "README.md",
    ".gitignore",
    ".env.example",
    "backend/pyproject.toml",
    "backend/requirements.txt",
    "backend/app/main.py",
    "backend/app/core/config.py",
    "backend/app/core/logging.py",
    "backend/app/core/exceptions.py",
    "backend/app/core/validators.py",
    "backend/app/db/connection.py",
    "backend/app/db/migrations.py",
    "backend/app/db/dependencies.py",
    "backend/app/api/v1/router.py",
    "backend/app/api/v1/health.py",
    "backend/app/api/v1/projects.py",
    "backend/app/api/v1/conversations.py",
    "backend/app/api/v1/settings.py",
    "backend/app/api/v1/knowledge.py",
    "backend/app/knowledge/__init__.py",
    "backend/app/knowledge/chunker.py",
    "backend/app/knowledge/query.py",
    "backend/app/knowledge/service.py",
    "backend/app/ai/modes.py",
    "backend/app/ai/orchestrator.py",
    "backend/app/ai/gguf_manager.py",
    "backend/app/ai/advisor.py",
    "backend/app/api/v1/models.py",
    "backend/app/schemas/models.py",
    "backend/app/api/v1/studio.py",
    "backend/app/schemas/studio.py",
    "backend/app/studio/__init__.py",
    "backend/app/studio/bridge.py",
    "backend/app/studio/luau_validator.py",
    "backend/app/studio/plugin_source.py",
    "backend/app/api/v1/builder.py",
    "backend/app/builder/__init__.py",
    "backend/app/builder/generator.py",
    "backend/app/builder/validator.py",
    "backend/app/builder/service.py",
    "backend/app/schemas/builder.py",
    "backend/app/schemas/health.py",
    "backend/app/schemas/projects.py",
    "backend/app/schemas/conversations.py",
    "backend/app/schemas/settings.py",
    "backend/app/schemas/knowledge.py",
    "backend/app/services/common.py",
    "backend/app/services/project_service.py",
    "backend/app/services/export_service.py",
    "backend/app/services/conversation_service.py",
    "backend/app/services/settings_service.py",
    "backend/tests/conftest.py",
    "backend/tests/test_config.py",
    "backend/tests/test_health.py",
    "backend/tests/test_database.py",
    "backend/tests/test_projects_api.py",
    "backend/tests/test_export_and_files.py",
    "backend/tests/test_conversations_settings_api.py",
    "backend/tests/test_knowledge.py",
    "backend/tests/test_modes_orchestrator.py",
    "backend/tests/test_builder.py",
    "backend/tests/test_model_management.py",
    "backend/tests/test_studio_integration.py",
    "frontend/.env.example",
    "frontend/package.json",
    "frontend/tsconfig.json",
    "frontend/tsconfig.node.json",
    "frontend/vite.config.ts",
    "frontend/vitest.config.ts",
    "frontend/index.html",
    "frontend/src/main.tsx",
    "frontend/src/App.tsx",
    "frontend/src/config/env.ts",
    "frontend/src/services/apiClient.ts",
    "frontend/src/hooks/useBackendStatus.ts",
    "frontend/src/types/navigation.ts",
    "frontend/src/components/Icons.tsx",
    "frontend/src/components/Sidebar.tsx",
    "frontend/src/components/TopBar.tsx",
    "frontend/src/components/StatusBar.tsx",
    "frontend/src/components/ModuleNotice.tsx",
    "frontend/src/pages/DashboardPage.tsx",
    "frontend/src/pages/ModulePages.tsx",
    "frontend/src/pages/ProjectsPage.tsx",
    "frontend/src/pages/EditorPage.tsx",
    "frontend/src/pages/StudioPage.tsx",
    "frontend/src/pages/GameBuilderPage.tsx",
    "frontend/src/pages/KnowledgePage.tsx",
    "frontend/src/pages/ModelsPage.tsx",
    "frontend/src/pages/SettingsPage.tsx",
    "frontend/src/components/LuauCodeHighlighter.tsx",
    "frontend/src/utils/robloxTree.ts",
    "frontend/src/styles/tokens.css",
    "frontend/src/styles/layout.css",
    "frontend/tests/setup.ts",
    "frontend/tests/env.test.ts",
    "frontend/tests/apiClient.test.ts",
    "frontend/tests/App.test.tsx",
    "frontend/tests/ProjectsPage.test.tsx",
    "frontend/tests/EditorPage.test.tsx",
    "frontend/tests/StudioPage.test.tsx",
    "frontend/tests/KnowledgePage.test.tsx",
    "frontend/tests/ModelsPage.test.tsx",
    "frontend/tests/GameBuilderPage.test.tsx"
)

foreach ($rel in $requiredFiles) {
    Assert-Check "File exists: $rel" { Test-Path (Join-Path $Root $rel) }
}

foreach ($jsonFile in @("frontend/package.json", "frontend/tsconfig.json", "frontend/tsconfig.node.json")) {
    Assert-Check "Valid JSON: $jsonFile" {
        $null = Get-Content -Raw (Join-Path $Root $jsonFile) | ConvertFrom-Json
        $true
    }
}

Assert-Check "Backend .env.example enforces CPU-first defaults" {
    $envText = Get-Content -Raw (Join-Path $Root ".env.example")
    ($envText -match "DEPLOYMENT_MODE=local") -and
    ($envText -match "INFERENCE_DEVICE=cpu") -and
    ($envText -match "INFERENCE_GPU_LAYERS=0")
}

Assert-Check "Frontend .env.example exposes no secrets" {
    $feLines = Get-Content (Join-Path $Root "frontend/.env.example") | Where-Object { $_ -notmatch "^\s*#" -and $_ -match "=" }
    $feKeys = ($feLines | ForEach-Object { ($_ -split "=", 2)[0].Trim() }) -join "`n"
    ($feKeys -match "VITE_API_BASE_URL") -and
    ($feKeys -notmatch "TOKEN|SECRET|API_KEY|PASSWORD")
}

Assert-Check "Frontend does not reference paid third-party AI SDKs or server secrets" {
    $feFiles = Get-ChildItem (Join-Path $Root "frontend/src") -Recurse -File
    $bad = $feFiles | Select-String -Pattern "SERVER_ACCESS_TOKEN|OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|GROQ_API_KEY"
    $null -eq $bad
}

Assert-Check "Frontend and backend health endpoints match (/api/v1/health)" {
    $apiClient = Get-Content -Raw (Join-Path $Root "frontend/src/services/apiClient.ts")
    $beRouter = Get-Content -Raw (Join-Path $Root "backend/app/api/v1/router.py")
    $beHealth = Get-Content -Raw (Join-Path $Root "backend/app/api/v1/health.py")
    ($apiClient -match "/api/v1/health") -and ($beRouter -match "/api/v1") -and ($beHealth -match '"/health"')
}

Assert-Check "Navigation module list defines all 8 required IANKHIM ULTRA modules" {
    $navFile = Get-Content -Raw (Join-Path $Root "frontend/src/types/navigation.ts")
    $requiredIds = @('"dashboard"', '"workspace"', '"builder"', '"projects"', '"editor"', '"knowledge"', '"models"', '"settings"')
    $allFound = $true
    foreach ($id in $requiredIds) {
        if ($navFile -notmatch [regex]::Escape($id)) { $allFound = $false }
    }
    $allFound
}

# Optional runtime checks (prefer backend/.venv when present)
$venvPython = Join-Path $Root "backend/.venv/Scripts/python.exe"
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (Test-Path $venvPython) {
    Write-Host "Backend venv detected at $venvPython; checking pytest..." -ForegroundColor Cyan
    Push-Location (Join-Path $Root "backend")
    try {
        & $venvPython -m pytest
        Assert-Check "Backend pytest suite passed" { $LASTEXITCODE -eq 0 }
    } finally {
        Pop-Location
    }
} elseif ($pythonCmd -and ($pythonCmd.Source -notmatch "WindowsApps")) {
    Write-Host "Python detected at $($pythonCmd.Source); checking pytest..." -ForegroundColor Cyan
    Push-Location (Join-Path $Root "backend")
    try {
        & python -m pytest
        Assert-Check "Backend pytest suite passed" { $LASTEXITCODE -eq 0 }
    } finally {
        Pop-Location
    }
} else {
    Write-Host "[SKIP] Python 3.11+ not installed on PATH; backend pytest skipped." -ForegroundColor Yellow
    $Skipped++
}

$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if ($nodeCmd) {
    Write-Host "Node.js detected at $($nodeCmd.Source); checking frontend..." -ForegroundColor Cyan
    if (Test-Path (Join-Path $Root "frontend/node_modules")) {
        Push-Location (Join-Path $Root "frontend")
        try {
            & npm test
            Assert-Check "Frontend vitest suite passed" { $LASTEXITCODE -eq 0 }
            & npm run build
            Assert-Check "Frontend TypeScript & Vite build passed" { $LASTEXITCODE -eq 0 }
        } finally {
            Pop-Location
        }
    } else {
        Write-Host "[SKIP] frontend/node_modules not present; run 'npm install' in frontend/ first." -ForegroundColor Yellow
        $Skipped++
    }
} else {
    Write-Host "[SKIP] Node.js not installed on PATH; frontend tests/build skipped." -ForegroundColor Yellow
    $Skipped++
}

Write-Host ""
Write-Host "Summary: Passed=$Passed, Failed=$Failed, Skipped=$Skipped" -ForegroundColor Cyan
if ($Failed -gt 0) {
    exit 1
}
exit 0
