$ErrorActionPreference = "Continue"

$RootDir = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $RootDir "logs\demo-pids.json"

if (-not (Test-Path $PidFile)) {
    Write-Host "No active demo-pids.json found. Nothing to stop."
    exit 0
}

try {
    $Data = Get-Content -Path $PidFile -Raw | ConvertFrom-Json
    foreach ($Prop in @("frontend_pid", "backend_pid")) {
        $TargetPid = $Data.$Prop
        if ($TargetPid) {
            $Proc = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
            if ($Proc) {
                Write-Host "Stopping $Prop ($TargetPid) and child processes..."
                cmd.exe /c "taskkill /PID $TargetPid /T /F" | Out-Null
            }
        }
    }
} finally {
    Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
}

Write-Host "Campus360 AI demo processes stopped cleanly." -ForegroundColor Green
