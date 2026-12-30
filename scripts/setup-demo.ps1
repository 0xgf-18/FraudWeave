[CmdletBinding()]
param(
    [switch]$NoStart,
    [int]$Port = 8000,
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
Push-Location $backend
try {
    if (-not (Test-Path ".venv\Scripts\python.exe")) {
        & $Python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw "venv creation failed; install Python 3.12+ first" }
    }
    $py = Join-Path $backend ".venv\Scripts\python.exe"
    & $py -c "import uvicorn, fastapi, sqlalchemy, aiosqlite" 2>$null
    if ($LASTEXITCODE -ne 0) {
        & $py -m pip install --disable-pip-version-check -q -e .
        if ($LASTEXITCODE -ne 0) { throw "pip install failed (network required for first setup)" }
    }
    $envFile = Join-Path $backend ".env"
    if (-not (Test-Path $envFile)) {
        $hmac = (& $py -c "import base64,os; print(base64.b64encode(os.urandom(32)).decode())").Trim()
        $jwt = (& $py -c "import secrets; print(secrets.token_urlsafe(48))").Trim()
        $rev = (& $py -c "import secrets; print(secrets.token_urlsafe(32))").Trim()
        $lines = @(
            "SCAMSTOP_ENVIRONMENT=dev",
            "SCAMSTOP_LOG_LEVEL=INFO",
            "SCAMSTOP_DATABASE_URL=sqlite+aiosqlite:///./data/scamstop-demo.db",
            "SCAMSTOP_REDIS_URL=redis://localhost:6379/0",
            "SCAMSTOP_HMAC_ACTIVE_VERSION=v1",
            "SCAMSTOP_HMAC_KEYS={""v1"":""$hmac""}",
            "SCAMSTOP_JWT_SECRET=$jwt",
            "SCAMSTOP_ACCESS_TTL_SECONDS=900",
            "SCAMSTOP_REFRESH_TTL_SECONDS=2592000",
            "SCAMSTOP_AUTH_RATE_LIMIT=100",
            "SCAMSTOP_AUTH_RATE_WINDOW_SECONDS=60",
            "SCAMSTOP_REVIEWER_KEYS={""demo-reviewer"":""$rev""}",
            "SCAMSTOP_EVIDENCE_DIR=data/evidence"
        )
        Set-Content -Path $envFile -Value $lines -Encoding ASCII
        Write-Output "Generated backend/.env with fresh local secrets (gitignored)."
    }
    New-Item -ItemType Directory -Force -Path (Join-Path $backend "data\evidence") | Out-Null
    & $py -m scripts.init_demo_db
    if ($LASTEXITCODE -ne 0) { throw "demo database initialisation failed" }
    $keyLine = (Select-String -Path $envFile -Pattern '^SCAMSTOP_REVIEWER_KEYS=' | Select-Object -First 1).Line
    Write-Output "Reviewer config: $keyLine"
    Write-Output "Dashboard: http://127.0.0.1:$Port/dashboard/  (unlock with the demo-reviewer secret above)"
    Write-Output "API docs:  http://127.0.0.1:$Port/docs"
    if (-not $NoStart) {
        & $py -m uvicorn app.main:app --host 127.0.0.1 --port $Port
    }
} finally {
    Pop-Location
}
