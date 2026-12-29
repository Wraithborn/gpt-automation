param(
    [string]$InstallRoot = (Split-Path -Parent $MyInvocation.MyCommand.Path),
    [string]$PythonExe = "",
    [switch]$ConfirmDeploy
)

$ErrorActionPreference = "Stop"

function Write-Log([string]$msg) { Write-Host "[deploy_windows] $msg" }
function Fail([string]$msg) { Write-Host "[deploy_windows][ERROR] $msg"; exit 1 }

if ($env:OS -ne "Windows_NT" -and -not ($PSVersionTable.PSVersion.Major -ge 6 -and $IsWindows)) {
    Fail "This script is for Windows only. On Linux use deploy.sh."
}
if (-not $ConfirmDeploy) {
    Write-Host "Windows local deployment plan (requires explicit confirmation):"
    Write-Host "  InstallRoot : $InstallRoot"
    Write-Host "  Steps       : check Python 3.12 -> create grt-venv / outlook-register/.venv / paycore/venv -> install requirements -> init engine config -> start PayCore (8787) and panel (8765)"
    Write-Host "Run again with: powershell -NoProfile -ExecutionPolicy Bypass -File deploy_windows.ps1 -InstallRoot . -ConfirmDeploy"
    exit 2
}

$Root = (Resolve-Path -LiteralPath $InstallRoot).Path
if (-not (Test-Path -LiteralPath (Join-Path $Root "outlook-register\webui\app.py"))) { Fail "Not a gpt-automation repository root: $Root" }
if (-not (Test-Path -LiteralPath (Join-Path $Root "deploy_windows.ps1"))) { Fail "deploy_windows.ps1 not found under $Root" }

if (-not $PythonExe) {
    if ($env:GPTCONTROL_PYTHON) { $PythonExe = $env:GPTCONTROL_PYTHON }
    elseif (Get-Command python -ErrorAction SilentlyContinue) { $PythonExe = (Get-Command python).Source }
    elseif (Get-Command py -ErrorAction SilentlyContinue) {
        $py = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
        if (-not $py) { $py = & py -3 -c "import sys; print(sys.executable)" 2>$null }
        if ($py) { $PythonExe = ($py | Select-Object -Last 1).Trim() }
    }
}
if (-not $PythonExe -or -not (Test-Path -LiteralPath $PythonExe)) { Fail "Python 3.12 x64 not found. Install Python 3.12 and pass -PythonExe C:\Path\python.exe" }
& $PythonExe -c "import sys; assert sys.version_info >= (3,12), 'Python >= 3.12 required'; assert sys.maxsize > 2**32, '64-bit Python required'"
if ($LASTEXITCODE -ne 0) { Fail "Python check failed: need 64-bit Python >= 3.12" }

$GrtVenv = Join-Path $Root "grt-venv"
$OutVenv = Join-Path $Root "outlook-register\.venv"
$PayVenv = Join-Path $Root "paycore\venv"

function Ensure-Venv([string]$venvDir) {
    $py = Join-Path $venvDir "Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $py)) {
        Write-Log "creating venv: $venvDir"
        & $PythonExe -m venv $venvDir
        if ($LASTEXITCODE -ne 0) { throw "python -m venv failed: $venvDir" }
    }
    if (-not (Test-Path -LiteralPath $py)) { throw "venv python missing: $py" }
    return $py
}
function Install-Req([string]$py, [string]$req) {
    if (-not (Test-Path -LiteralPath $req)) { throw "requirements file missing: $req" }
    Write-Log "pip install -r $req"
    & $py -m pip install --disable-pip-version-check -q --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed for $py" }
    & $py -m pip install --disable-pip-version-check -q -r $req
    if ($LASTEXITCODE -ne 0) { throw "pip install failed for $req" }
}
function New-Dir([string]$path) { if (-not (Test-Path -LiteralPath $path)) { New-Item -ItemType Directory -Force -Path $path | Out-Null } }

foreach ($d in @(
    "outlook-register\logs", "outlook-register\webui\logs", "outlook-register\webui\grt_runs",
    "register-engine-main\runtime", "paycore\data", "paycore\logs", "paycore\run",
    "data\run", "data\RegisterEngine\config", "logs"
)) { New-Dir (Join-Path $Root $d) }

Write-Log "step 1/5: register-engine venv"
$grtPy = Ensure-Venv $GrtVenv
$engineReqWin = Join-Path $Root "register-engine-main\requirements-windows.txt"
if (Test-Path -LiteralPath $engineReqWin) { Install-Req $grtPy $engineReqWin } else { Install-Req $grtPy (Join-Path $Root "register-engine-main\requirements.txt") }

Write-Log "step 2/5: outlook-register venv"
$outPy = Ensure-Venv $OutVenv
Install-Req $outPy (Join-Path $Root "outlook-register\requirements.txt")

Write-Log "step 3/5: paycore venv"
$payPy = Ensure-Venv $PayVenv
$payReqWin = Join-Path $Root "paycore\requirements-windows.txt"
if (Test-Path -LiteralPath $payReqWin) { Install-Req $payPy $payReqWin } else { Install-Req $payPy (Join-Path $Root "paycore\requirements.txt") }

Write-Log "step 4/5: initialize engine config and refund env template"
Push-Location (Join-Path $Root "register-engine-main")
try {
    $env:ENGINE_REGISTER_CONFIG_DIR = Join-Path $Root "data\RegisterEngine\config"
    $oldEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $initOut = & $grtPy -m sms_tool --init-config 2>&1
    $initRc = $LASTEXITCODE
    $ErrorActionPreference = $oldEap
    if ($initRc -ne 0) { throw ("engine --init-config failed: " + (($initOut | Select-Object -Last 4) -join " ")) }
    Write-Log "engine config initialized at data\RegisterEngine\config"
} finally { Pop-Location }
$refundEnv = Join-Path $Root "support_refund\.env"
if (-not (Test-Path -LiteralPath $refundEnv)) {
    Copy-Item -LiteralPath (Join-Path $Root "support_refund\.env.example") -Destination $refundEnv
    Write-Log "created support_refund\.env from example (fill your own AI_API_KEY and refund proxy)"
}

Write-Log "step 5/5: start PayCore and panel processes"
& (Join-Path $Root "start_windows.ps1") -InstallRoot $Root
if ($LASTEXITCODE -ne 0) { Fail "start_windows.ps1 failed" }

Write-Host ""
Write-Host "Windows local deployment finished."
Write-Host "Panel  : http://127.0.0.1:8765/"
Write-Host "PayCore: http://127.0.0.1:8787/"
Write-Host "Next   : edit support_refund\.env, import Outlook mailboxes and proxies in panel, generate PayCore API key, implement your card platform adapter in paycore\app\cardplatform.py."
Write-Host "Stop   : powershell -NoProfile -ExecutionPolicy Bypass -File stop_windows.ps1 -InstallRoot `"$Root`""
