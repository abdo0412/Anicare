<#
.SYNOPSIS
  AniCare WAMS Microservices Pipeline Verification Script (Section 5: Guide de déploiement).
.DESCRIPTION
  Verifies all 5 required checkpoints of the microservices stack:
    1. Consul Service Registry & Discovery (accounts, vet, worker)
    2. Traefik Reverse Proxy & Load Balancer routing (/accounts/whoami, /vet/whoami, /worker/whoami)
    3. Accounts Authentication Service (register -> approve -> login token -> verify)
    4. Inter-service Discovery via Consul (/vet/call-accounts)
    5. Asynchronous Communication via RabbitMQ -> Worker (/worker/events)
#>
param(
    [string]$GatewayUrl = "http://localhost:8000",
    [string]$ConsulUrl  = "http://localhost:8500",
    [string]$RabbitUrl  = "http://localhost:15672",
    [string]$RabbitUser = "anicare",
    [string]$RabbitPass = "anicare_mq"
)

$ErrorActionPreference = "Continue"

function Step($title) {
    Write-Host "`n=== $title ===" -ForegroundColor Cyan
}

Step "1. Service Registry & Discovery (Consul: $ConsulUrl)"
try {
    $services = Invoke-RestMethod "$ConsulUrl/v1/catalog/services"
    Write-Host "Registered services:" ($services.PSObject.Properties.Name -join ", ") -ForegroundColor Green
    foreach ($svc in @("accounts", "vet", "worker")) {
        $nodes = Invoke-RestMethod "$ConsulUrl/v1/health/service/$svc?passing=true"
        Write-Host ("  - {0}: {1} healthy instance(s)" -f $svc, $nodes.Count)
        foreach ($n in $nodes) {
            Write-Host ("      -> {0}:{1} (ID: {2})" -f $n.Service.Address, $n.Service.Port, $n.Service.ID)
        }
    }
} catch {
    Write-Host "Consul check failed: $($_.Exception.Message)" -ForegroundColor Red
}

Step "2. Reverse Proxy & Load Balancing (Traefik: $GatewayUrl)"
foreach ($ep in @("/accounts/health", "/vet/health", "/worker/health")) {
    try {
        $r = Invoke-RestMethod "$GatewayUrl$ep"
        Write-Host ("  GET {0} -> {1}" -f $ep, ($r | ConvertTo-Json -Compress)) -ForegroundColor Green
    } catch {
        Write-Host ("  GET {0} -> FAILED: {1}" -f $ep, $_.Exception.Message) -ForegroundColor Red
    }
}
Write-Host "Load-balancing probe (5 requests to /accounts/whoami):"
1..5 | ForEach-Object {
    try {
        $w = Invoke-RestMethod "$GatewayUrl/accounts/whoami"
        Write-Host ("  #{0} -> container={1}" -f $_, $w.container)
    } catch {
        Write-Host ("  #{0} -> FAILED" -f $_) -ForegroundColor Red
    }
}

Step "3. Inter-service Discovery Proof (/vet/call-accounts)"
try {
    $disc = Invoke-RestMethod "$GatewayUrl/vet/call-accounts"
    Write-Host ("  OK -> {0}" -f ($disc | ConvertTo-Json -Compress)) -ForegroundColor Green
} catch {
    Write-Host "  Discovery call failed: $($_.Exception.Message)" -ForegroundColor Red
}

Step "4. Authentication Token Lifecycle (Accounts Service)"
try {
    $uname = "wams_demo_" + (Get-Random -Maximum 99999)
    $reg = Invoke-RestMethod -Method Post "$GatewayUrl/accounts/register" -ContentType "application/json" -Body (@{
        username = $uname; password = "Password123!"; role = "FARMER"; full_name = "Demo Farmer"
    } | ConvertTo-Json)
    Write-Host ("  Registered user_id={0} (status={1})" -f $reg.user_id, $reg.status) -ForegroundColor Green

    $approved = Invoke-RestMethod -Method Post "$GatewayUrl/accounts/accounts/$($reg.user_id)/status" -ContentType "application/json" -Body (@{
        status = "active"
    } | ConvertTo-Json)
    Write-Host ("  Approved user_id={0} (status={1})" -f $approved.user_id, $approved.status) -ForegroundColor Green

    $login = Invoke-RestMethod -Method Post "$GatewayUrl/accounts/login" -ContentType "application/json" -Body (@{
        username = $uname; password = "Password123!"
    } | ConvertTo-Json)
    Write-Host ("  Issued signed token (length={0})" -f $login.token.Length) -ForegroundColor Green

    $verify = Invoke-RestMethod "$GatewayUrl/accounts/verify" -Headers @{ Authorization = "Bearer $($login.token)" }
    Write-Host ("  Verified token -> valid={0}, role={1}" -f $verify.valid, $verify.claims.role) -ForegroundColor Green
} catch {
    Write-Host "  Auth flow failed: $($_.Exception.Message)" -ForegroundColor Red
}

Step "5. Asynchronous Communication Proof (RabbitMQ -> Worker)"
try {
    $pair = "${RabbitUser}:${RabbitPass}"
    $auth = "Basic " + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes($pair))
    $payload = @{
        event_type = "pipeline.verification"
        source     = "verify_pipeline.ps1"
        payload    = @{ message = "Test asynchrone RabbitMQ -> Worker WAMS" }
    } | ConvertTo-Json -Compress

    Invoke-RestMethod -Method Post "$RabbitUrl/api/exchanges/%2F/amq.default/publish" -Headers @{ Authorization = $auth } -ContentType "application/json" -Body (@{
        properties       = @{ content_type = "application/json"; delivery_mode = 2 }
        routing_key      = "anicare.events"
        payload          = $payload
        payload_encoding = "string"
    } | ConvertTo-Json) | Out-Null
    Write-Host "  Published event to RabbitMQ queue 'anicare.events'." -ForegroundColor Green

    Start-Sleep -Seconds 2
    $workerEvents = Invoke-RestMethod "$GatewayUrl/worker/events"
    Write-Host ("  Worker processed_count={0}, broker_connected={1}" -f $workerEvents.processed_count, $workerEvents.broker_connected) -ForegroundColor Green
    if ($workerEvents.events.Count -gt 0) {
        Write-Host ("  Latest processed event: [{0}] {1}" -f $workerEvents.events[0].event_type, $workerEvents.events[0].summary) -ForegroundColor Green
    }
} catch {
    Write-Host "  Async RabbitMQ check failed: $($_.Exception.Message)" -ForegroundColor Red
}
