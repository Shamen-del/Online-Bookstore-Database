# Usage: .\backup\backup.ps1   (PostgreSQL bin folder must be on PATH)
$ErrorActionPreference = "Stop"
$file = Join-Path $PSScriptRoot ("bookstore_{0}.dump" -f (Get-Date -Format yyyyMMdd_HHmmss))
pg_dump -U postgres -h localhost -Fc -f $file bookstore
if ($LASTEXITCODE -ne 0) { throw "Backup failed" }
Write-Host "Saved $file"
