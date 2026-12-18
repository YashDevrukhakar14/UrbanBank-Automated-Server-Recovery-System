# Logical backup of the UrbanBank database to .\backups (Windows PowerShell 5+/7).
#   .\scripts\backup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
New-Item -ItemType Directory -Force backups | Out-Null
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd-HHmmss")
$out = "backups/urbanbank-$stamp.dump"
# Write inside the container, then copy out: avoids PowerShell re-encoding binary stdout.
docker compose exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --compress=6 -f /tmp/backup.dump'
$cid = (docker compose ps -q postgres).Trim()
docker cp "${cid}:/tmp/backup.dump" $out
docker compose exec -T postgres rm -f /tmp/backup.dump
$size = (Get-Item $out).Length
if ($size -lt 1024) { throw "Backup looks empty ($size bytes): $out" }
Write-Host "Wrote $out ($size bytes)"
Get-ChildItem backups -Filter "urbanbank-*.dump" | Sort-Object LastWriteTime -Descending | Select-Object -Skip 14 |
  ForEach-Object { Remove-Item $_.FullName; Write-Host "Pruned $($_.Name)" }
