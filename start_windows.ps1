param(
    [string]$InstallRoot = (Split-Path -Parent $MyInvocation.MyCommand.Path)
)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path -LiteralPath $InstallRoot).Path
$runDir = Join-Path $Root "data\run"
$logDir = Join-Path $Root "logs"
foreach ($d in @($runDir, $logDir)) { if (-not (Test-Path -LiteralPath $d)) { New-Item -ItemType Directory -Force -Path $d | Out-Null } }
$pidFile = Join-Path $runDir "windows-pids.json"

if (Test-Path -LiteralPath $pidFile) {
    try {
        $old = Get-Content -LiteralPath $pidFile -Raw | ConvertFrom-Json
        $p1 = Get-Process -Id ([int]$old.paycore_pid) -ErrorAction SilentlyContinue
        $p2 = Get-Process -Id ([int]$old.panel_pid) -ErrorAction SilentlyContinue
        if ($p1 -and $p2) {
            Write-Host "[start_windows] already running: paycore_pid=$($old.paycore_pid) panel_pid=$($old.panel_pid)"
            exit 0
        }
    } catch {}
}

$grtPy = Join-Path $Root "grt-venv\Scripts\python.exe"
$outPy = Join-Path $Root "outlook-register\.venv\Scripts\python.exe"
$payPy = Join-Path $Root "paycore\venv\Scripts\python.exe"
foreach ($p in @($grtPy, $outPy, $payPy)) { if (-not (Test-Path -LiteralPath $p)) { Write-Host "[start_windows][ERROR] missing venv python: $p (run deploy_windows.ps1 first)"; exit 1 } }

$env:PAYCORE_HOME = Join-Path $Root "paycore"
$env:PAYCORE_MODULES = Join-Path $Root "paycore\modules"
$env:PAYCORE_DATA = Join-Path $Root "paycore\data"
$env:PAYCORE_LOGS = Join-Path $Root "paycore\logs"
$env:PAYCORE_RUN = Join-Path $Root "paycore\run"
$env:GPTCONTROL_ENGINE_ROOT = Join-Path $Root "register-engine-main"
$env:GPTCONTROL_GRT_PYTHON = $grtPy
$env:ENGINE_REGISTER_CONFIG_DIR = Join-Path $Root "data\RegisterEngine\config"
$env:PYTHONUNBUFFERED = "1"
$env:PYTHONIOENCODING = "utf-8"

Write-Host "[start_windows] starting PayCore on 127.0.0.1:8787 ..."
$pcOut = Join-Path $logDir "paycore.out.log"
$pcErr = Join-Path $logDir "paycore.err.log"
$pc = Start-Process -FilePath $payPy -ArgumentList @("-m", "uvicorn", "app.server:app", "--host", "127.0.0.1", "--port", "8787", "--log-level", "warning") -WorkingDirectory (Join-Path $Root "paycore") -WindowStyle Hidden -PassThru -RedirectStandardOutput $pcOut -RedirectStandardError $pcErr

Write-Host "[start_windows] starting panel on 127.0.0.1:8765 ..."
$pOut = Join-Path $logDir "panel.out.log"
$pErr = Join-Path $logDir "panel.err.log"
$panel = Start-Process -FilePath $outPy -ArgumentList @("start_webui.py", "--no-browser", "--host", "127.0.0.1", "--port", "8765") -WorkingDirectory (Join-Path $Root "outlook-register") -WindowStyle Hidden -PassThru -RedirectStandardOutput $pOut -RedirectStandardError $pErr

@{
    root = $Root
    paycore_pid = $pc.Id
    panel_pid = $panel.Id
    started_at = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content -LiteralPath $pidFile -Encoding UTF8

$panelOk = $false
for ($i = 0; $i -lt 25; $i++) {
    Start-Sleep -Milliseconds 800
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8765/api/ready" -TimeoutSec 2
        if ($r.StatusCode -eq 200) { $panelOk = $true; break }
    } catch {}
}
$payOk = $false
for ($i = 0; $i -lt 15; $i++) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8787/" -TimeoutSec 2
        if ($r.StatusCode -eq 200) { $payOk = $true; break }
    } catch {}
    Start-Sleep -Milliseconds 500
}
Write-Host "[start_windows] panel_ready=$panelOk (8765) paycore_root=$payOk (8787)"
if (-not $panelOk -or -not $payOk) {
    Write-Host "[start_windows][ERROR] service did not become ready; check logs: $logDir\panel.out.log, panel.err.log, paycore.out.log, paycore.err.log"
    exit 1
}
Write-Host "[start_windows] panel http://127.0.0.1:8765/ ; paycore http://127.0.0.1:8787/"
