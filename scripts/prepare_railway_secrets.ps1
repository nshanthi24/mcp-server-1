# Encode local Google secrets for Railway Variables (Option B).
# Usage (from repo root):
#   powershell -ExecutionPolicy Bypass -File .\scripts\prepare_railway_secrets.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$CredsPath = Join-Path $Root "credentials.json"
if (-not (Test-Path -LiteralPath $CredsPath)) {
    $found = Get-ChildItem -LiteralPath $Root -Filter "client_secret*.json" -File -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($null -eq $found) {
        throw "No credentials.json or client_secret*.json found in $Root"
    }
    $CredsPath = $found.FullName
}

$TokenPath = Join-Path $Root "token.json"
if (-not (Test-Path -LiteralPath $TokenPath)) {
    throw "token.json not found. Run: uv run python scripts/generate_token.py"
}

$CredsB64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($CredsPath))
$TokenB64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($TokenPath))
$ApiKey = -join ((1..48) | ForEach-Object { "{0:x}" -f (Get-Random -Max 16) })

$OutDir = Join-Path $Root ".railway"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$OutFile = Join-Path $OutDir "variables.env"

@(
    "# Paste these into Railway → Service → Variables"
    "# DO NOT commit this file (gitignored)"
    ""
    "MCP_TRANSPORT=http"
    "MCP_HOST=0.0.0.0"
    "MCP_API_KEY=$ApiKey"
    "GOOGLE_CREDENTIALS_PATH=/secrets/credentials.json"
    "GOOGLE_TOKEN_PATH=/secrets/token.json"
    "LOG_LEVEL=INFO"
    ""
    "GOOGLE_CREDENTIALS_B64=$CredsB64"
    "GOOGLE_TOKEN_B64=$TokenB64"
) | Set-Content -LiteralPath $OutFile -Encoding utf8

Write-Host "Credentials source: $CredsPath"
Write-Host "Wrote Railway variables to: $OutFile"
Write-Host ""
Write-Host "Next:"
Write-Host "  1. Open Railway → your service → Variables"
Write-Host "  2. Import/RAW paste from .railway/variables.env"
Write-Host "  3. Generate a public domain and deploy"
Write-Host "  4. Test: curl https://<domain>/health"
