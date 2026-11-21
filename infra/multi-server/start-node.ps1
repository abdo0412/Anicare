# ==============================================================================
# Anicar Multi-Server Launcher (Windows PowerShell)
# Usage:
#   .\start-node.ps1 -Role core
#   .\start-node.ps1 -Role accounts
#   .\start-node.ps1 -Role vet [-Action seed]
#   .\start-node.ps1 -Role worker [-Action logs]
# ==============================================================================
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("core", "accounts", "vet", "worker")]
    [string]$Role,

    [ValidateSet("up", "down", "logs", "seed")]
    [string]$Action = "up"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$ComposeFile = "docker-compose.$Role.yml"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "[!] Created .env from .env.example." -ForegroundColor Yellow
    Write-Host "    Edit infra\multi-server\.env to set CORE_IP and NODE_IP, then re-run." -ForegroundColor Yellow
    exit 1
}

# Parse CORE_IP and NODE_IP for quick validation
$EnvVars = @{}
Get-Content ".env" | ForEach-Object {
    $line = $_.Trim()
    if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
        $parts = $line.Split("=", 2)
        $EnvVars[$parts[0].Trim()] = $parts[1].Trim()
    }
}

if (-not $EnvVars["CORE_IP"] -or -not $EnvVars["NODE_IP"]) {
    Write-Host "[ERROR] CORE_IP and NODE_IP must be set in infra\multi-server\.env" -ForegroundColor Red
    exit 1
}

Write-Host "=== Anicar Multi-Server Node: $Role (NODE_IP=$($EnvVars['NODE_IP']), CORE_IP=$($EnvVars['CORE_IP'])) ===" -ForegroundColor Cyan

switch ($Action) {
    "up" {
        if ($Role -eq "core") {
            docker compose --env-file .env -f $ComposeFile up -d
        } else {
            docker compose --env-file .env -f $ComposeFile up --build -d
        }
        Write-Host "[OK] Node '$Role' started." -ForegroundColor Green
    }
    "down" {
        docker compose --env-file .env -f $ComposeFile down
    }
    "logs" {
        docker compose --env-file .env -f $ComposeFile logs -f
    }
    "seed" {
        if ($Role -ne "vet") {
            Write-Host "[ERROR] -Action seed is only valid for -Role vet." -ForegroundColor Red
            exit 1
        }
        docker compose --env-file .env -f $ComposeFile exec vet python manage.py seed_demo
    }
}
