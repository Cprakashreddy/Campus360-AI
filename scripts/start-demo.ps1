param(
    [switch]$SeedExpoDemo,
    [switch]$BuildFrontend,
    [switch]$DevFrontend
)

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$LogsDir = Join-Path $RootDir "logs"
$PidFile = Join-Path $LogsDir "demo-pids.json"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$BackendEnvFile = Join-Path $BackendDir ".env"

if (-not (Test-Path $LogsDir)) {
    New-Item -ItemType Directory -Path $LogsDir | Out-Null
}

Write-Host "=== Campus360 AI - Local Expo Startup ===" -ForegroundColor Cyan

if (-not (Test-Path $VenvPython)) {
    throw "Python virtual environment not found at $VenvPython. Create it and install backend requirements first."
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    throw "Node.js is required on PATH."
}
if (-not (Test-Path (Join-Path $BackendDir "ml\artifacts\manifest.json"))) {
    throw "Missing ML artifacts (backend/ml/artifacts/manifest.json). Run python -m scripts.train_models first."
}

# Detect active local IPv4 addresses for smartphone QR code verification
$LanIps = @()
try {
    $LanIps = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
        Where-Object {
            $_.IPAddress -ne "127.0.0.1" -and
            $_.IPAddress -notlike "169.254.*" -and
            $_.AddressState -eq "Preferred"
        } |
        Select-Object -ExpandProperty IPAddress)
} catch {
    $LanIps = @()
}

if ($LanIps.Count -gt 0) {
    Write-Host ("Detected LAN IPv4 addresses: " + ($LanIps -join ", ")) -ForegroundColor Green
} else {
    Write-Warning "No active LAN IPv4 detected. Smartphone QR scanning requires laptop and phone on the same Wi-Fi/hotspot."
}

if (Test-Path $BackendEnvFile) {
    $BaseUrlLine = Select-String -Path $BackendEnvFile -Pattern '^PUBLIC_APP_BASE_URL=' | Select-Object -First 1
    if ($BaseUrlLine) {
        $ConfiguredUrl = ($BaseUrlLine.Line -split '=', 2)[1].Trim().Trim('"')
        Write-Host "Configured PUBLIC_APP_BASE_URL: $ConfiguredUrl"
        if ($ConfiguredUrl -match "localhost|127\.0\.0\.1") {
            Write-Warning "PUBLIC_APP_BASE_URL points to localhost/127.0.0.1. Smartphones CANNOT scan localhost QR URLs! Set PUBLIC_APP_BASE_URL=http://<YOUR_LAN_IP>:3000 in backend/.env."
        } elseif ($LanIps.Count -gt 0) {
            $MatchedIp = $LanIps | Where-Object { $ConfiguredUrl -match [regex]::Escape($_) }
            if (-not $MatchedIp) {
                Write-Warning ("PUBLIC_APP_BASE_URL ($ConfiguredUrl) does not match any active LAN IPv4 (" + ($LanIps -join ", ") + "). Re-check ipconfig before printing QR codes.")
            } elseif ($ConfiguredUrl -match '^http://' -and $ConfiguredUrl -notmatch ':\d+($|/)') {
                Write-Warning "PUBLIC_APP_BASE_URL ($ConfiguredUrl) has no port specified. Next.js runs on port 3000, so smartphone QR scans need http://<YOUR_LAN_IP>:3000 unless a port 80 proxy is configured."
            }
        }
    }
}

Push-Location $BackendDir
try {
    Write-Host "Applying Alembic migrations..."
    & $VenvPython -m app.db.migrate
    if ($LASTEXITCODE -ne 0) { throw "Database migration failed." }

    Write-Host "Running idempotent baseline seed..."
    & $VenvPython -m app.db.seed
    if ($LASTEXITCODE -ne 0) { throw "Baseline seed failed." }

    if ($SeedExpoDemo) {
        Write-Host "Applying idempotent Expo demo dataset (~100 synthetic complaints)..."
        & $VenvPython -m scripts.seed_expo_demo
        if ($LASTEXITCODE -ne 0) { throw "Expo demo seed failed." }
    }
} finally {
    Pop-Location
}

if ((-not $DevFrontend) -and ($BuildFrontend -or (-not (Test-Path (Join-Path $FrontendDir ".next"))))) {
    Write-Host "Building Next.js production bundle..."
    Push-Location $FrontendDir
    try {
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Next.js build failed." }
    } finally {
        Pop-Location
    }
}

if (Test-Path $PidFile) {
    Write-Host "Cleaning up previous managed demo PIDs if still active..."
    & (Join-Path $PSScriptRoot "stop-demo.ps1")
}

$BackendStdout = Join-Path $LogsDir "backend-demo.stdout.log"
$BackendStderr = Join-Path $LogsDir "backend-demo.stderr.log"
$FrontendStdout = Join-Path $LogsDir "frontend-demo.stdout.log"
$FrontendStderr = Join-Path $LogsDir "frontend-demo.stderr.log"

Write-Host "Starting FastAPI backend on loopback 127.0.0.1:8000..."
$BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -RedirectStandardOutput $BackendStdout `
    -RedirectStandardError $BackendStderr `
    -PassThru `
    -WindowStyle Hidden

$Healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    try {
        $Resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/v1/health" -UseBasicParsing -TimeoutSec 2
        if ($Resp.StatusCode -eq 200) {
            $Healthy = $true
            break
        }
    } catch {
        # Wait for backend startup
    }
}
if (-not $Healthy) {
    Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    throw "Backend failed to answer /api/v1/health within 30s. Check $BackendStderr"
}
Write-Host "Backend healthy on http://127.0.0.1:8000" -ForegroundColor Green

$FrontendArgs = if ($DevFrontend) {
    "run", "dev", "--", "--hostname", "0.0.0.0", "--port", "3000"
} else {
    "run", "start", "--", "--hostname", "0.0.0.0", "--port", "3000"
}

Write-Host "Starting Next.js frontend on 0.0.0.0:3000..."
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList $FrontendArgs `
    -WorkingDirectory $FrontendDir `
    -RedirectStandardOutput $FrontendStdout `
    -RedirectStandardError $FrontendStderr `
    -PassThru `
    -WindowStyle Hidden

$FrontReady = $false
for ($j = 0; $j -lt 30; $j++) {
    Start-Sleep -Seconds 1
    try {
        $FrontResp = Invoke-WebRequest -Uri "http://127.0.0.1:3000/" -UseBasicParsing -TimeoutSec 2
        if ($FrontResp.StatusCode -eq 200) {
            $FrontReady = $true
            break
        }
    } catch {
        # Wait for frontend startup
    }
}
if (-not $FrontReady) {
    Stop-Process -Id $FrontendProc.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    throw "Frontend failed to respond on :3000 within 30s. Check $FrontendStderr"
}

@{
    backend_pid = $BackendProc.Id
    frontend_pid = $FrontendProc.Id
    started_at = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "=== Campus360 AI Demo Running ===" -ForegroundColor Green
Write-Host "Laptop Desktop URL : http://localhost:3000"
if ($LanIps.Count -gt 0) {
    Write-Host ("Smartphone LAN URL : http://" + $LanIps[0] + ":3000")
}
Write-Host "To stop cleanly    : .\scripts\stop-demo.ps1"
