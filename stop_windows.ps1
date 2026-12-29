param(
    [string]$InstallRoot = (Split-Path -Parent $MyInvocation.MyCommand.Path)
)
$ErrorActionPreference = "Continue"
$Root = (Resolve-Path -LiteralPath $InstallRoot).Path
$pidFile = Join-Path $Root "data\run\windows-pids.json"
if (-not (Test-Path -LiteralPath $pidFile)) { Write-Host "[stop_windows] no pid file: $pidFile"; exit 0 }
try {
    $info = Get-Content -LiteralPath $pidFile -Raw | ConvertFrom-Json
} catch {
    Write-Host "[stop_windows][ERROR] failed to read pid file: $pidFile"; exit 1
}
foreach ($name in @("panel_pid", "paycore_pid")) {
    $id = [int]$info.$name
    if ($id -gt 0) {
        $proc = Get-Process -Id $id -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "[stop_windows] stopping $name=$id"
            Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
        } else {
            Write-Host "[stop_windows] $name=$id already stopped"
        }
    }
}
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
Write-Host "[stop_windows] stopped."
