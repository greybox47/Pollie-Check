$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$Url = "http://127.0.0.1:5183/"
$Port = 5183

function Test-PollieCheck {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 1
        return ($r.StatusCode -eq 200 -and $r.Content -match "Pollie Check")
    }
    catch {
        return $false
    }
}

Clear-Host
Write-Host ""
Write-Host "Pollie Check - Federal" -ForegroundColor Cyan
Write-Host "======================" -ForegroundColor Cyan
Write-Host ""

if (Test-PollieCheck) {
    Write-Host "Pollie Check is already running." -ForegroundColor Green
    Start-Process $Url
    exit 0
}

if (-not (Get-Command node.exe -ErrorAction SilentlyContinue)) {
    Write-Host "Node.js is not installed." -ForegroundColor Red
    Write-Host ""
    Write-Host "Install Node.js LTS once from:"
    Write-Host "https://nodejs.org/"
    Write-Host ""
    Start-Process "https://nodejs.org/"
    Read-Host "Press Enter to close"
    exit 1
}

if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    Write-Host "npm was not found with Node.js." -ForegroundColor Red
    Read-Host "Press Enter to close"
    exit 1
}

Write-Host "Node: $(node.exe --version)"
Write-Host "npm:  $(npm.cmd --version)"
Write-Host ""

if (-not (Test-Path (Join-Path $PSScriptRoot "node_modules\.bin\vite.cmd"))) {
    Write-Host "First run: installing Pollie Check components..." -ForegroundColor Yellow
    Write-Host ""
    & (Join-Path $PSScriptRoot "setup.ps1")
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "Setup failed." -ForegroundColor Red
        Read-Host "Press Enter to close"
        exit 1
    }
}

try {
    $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop | Select-Object -First 1
}
catch {
    $listener = $null
}

if ($listener -and -not (Test-PollieCheck)) {
    Write-Host "Port $Port is already being used by another program." -ForegroundColor Red
    Write-Host "Close the old program using port $Port, then double-click START_POLLIE_CHECK.cmd again."
    Write-Host ""
    Read-Host "Press Enter to close"
    exit 1
}

Write-Host "Starting Pollie Check on port $Port..." -ForegroundColor Cyan

$runScript = Join-Path $PSScriptRoot "run.ps1"
$arguments = "-NoLogo -NoProfile -NoExit -ExecutionPolicy Bypass -File `"$runScript`""

Start-Process -FilePath "powershell.exe" `
    -ArgumentList $arguments `
    -WorkingDirectory $PSScriptRoot `
    -WindowStyle Normal

Write-Host "Waiting for Pollie Check to answer..." -ForegroundColor DarkGray

$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    if (Test-PollieCheck) {
        $ready = $true
        break
    }
}

if (-not $ready) {
    Write-Host ""
    Write-Host "Pollie Check did not answer on $Url" -ForegroundColor Red
    Write-Host "The separate Pollie Check PowerShell window contains the exact startup error."
    Write-Host ""
    Read-Host "Press Enter to close"
    exit 1
}

Write-Host "Pollie Check is ready." -ForegroundColor Green
Start-Process $Url
Start-Sleep -Seconds 1
exit 0
