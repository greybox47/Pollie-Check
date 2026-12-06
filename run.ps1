# Pollie Check — start local app (Windows PowerShell)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path "node_modules")) {
  Write-Host "Dependencies missing. Run .\setup.ps1 first." -ForegroundColor Yellow
  exit 1
}

Write-Host ""
Write-Host "Starting Pollie Check..."
Write-Host "When ready, open the Local address shown below (usually http://localhost:5183)."
Write-Host "Press Ctrl+C to stop."
Write-Host ""
npm.cmd run dev
