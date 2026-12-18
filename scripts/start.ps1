# One-command start on Windows:  .\scripts\start.ps1  [-Dev] [-Ci]
param([switch]$Dev, [switch]$Ci)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
python scripts/init_env.py
python scripts/check_prereqs.py
if ($LASTEXITCODE -ne 0) { throw "Prerequisite check failed" }
$files = @("-f", "docker-compose.yml")
if ($Dev) { $files += @("-f", "docker-compose.dev.yml") }
$profiles = @()
if ($Ci) { $profiles = @("--profile", "ci") }
docker compose @files @profiles up -d --build
if ($LASTEXITCODE -ne 0) { throw "docker compose up failed" }
python scripts/healthcheck.py --wait 180
Write-Host ""
Write-Host "Console     http://localhost:8080   (password: DEMO_USER_PASSWORD in .env)"
Write-Host "API docs    http://localhost:8080/api/docs"
Write-Host "Grafana     http://localhost:3001   (admin / GRAFANA_ADMIN_PASSWORD in .env)"
Write-Host "Prometheus  http://localhost:9090"
if ($Ci) { Write-Host "Jenkins     http://localhost:8081   (admin / JENKINS_ADMIN_PASSWORD in .env)" }
