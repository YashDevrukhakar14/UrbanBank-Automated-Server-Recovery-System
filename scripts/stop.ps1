# Stop the stack safely. Data volumes are kept unless you pass -DeleteData (asks for confirmation).
param([switch]$DeleteData)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if ($DeleteData) {
  $answer = Read-Host "Delete ALL UrbanBank data volumes (database, metrics, dashboards)? Type 'delete' to confirm"
  if ($answer -ne "delete") { Write-Host "Aborted."; exit 1 }
  docker compose --profile ci down -v
} else {
  docker compose --profile ci down
  Write-Host "Stopped. Data volumes kept."
}
