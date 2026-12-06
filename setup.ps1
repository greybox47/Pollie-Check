# Pollie Check — one-time local setup (Windows PowerShell)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host ""
Write-Host "Pollie Check setup"
Write-Host "=================="
Write-Host ""

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
  Write-Host "Node.js was not found." -ForegroundColor Red
  Write-Host "Install Node.js LTS from https://nodejs.org/ then run this script again."
  exit 1
}

Write-Host "Node: $(node -v)"
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
  Write-Host "npm was not found with Node.js." -ForegroundColor Red
  exit 1
}

Write-Host "npm:  $(npm.cmd -v)"
Write-Host ""
Write-Host "Installing dependencies (first run can take a minute)..."
npm.cmd install
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Next: run  .\run.ps1"
Write-Host ""
