# Restore a dump from scripts\backup.ps1. Destructive: requires -Confirm:$true style switch -Yes.
#   .\scripts\restore.ps1 -Dump backups\urbanbank-20261117-120000.dump -Yes
param(
  [Parameter(Mandatory = $true)][string]$Dump,
  [switch]$Yes
)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if (-not (Test-Path $Dump)) { throw "Dump not found: $Dump" }
if (-not $Yes) { throw "This replaces the current database with $Dump. Re-run with -Yes to confirm." }
docker compose stop api worker
$cid = (docker compose ps -q postgres).Trim()
docker cp $Dump "${cid}:/tmp/restore.dump"
docker compose exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction /tmp/restore.dump && rm -f /tmp/restore.dump'
docker compose run --rm migrate sh -c "alembic upgrade head"
docker compose start api worker
Write-Host "Restored $Dump"
