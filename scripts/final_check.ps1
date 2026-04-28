$ErrorActionPreference = "Stop"

function Get-EnvValue {
    param([string]$Name)
    $path = ".\.env"
    if (-not (Test-Path $path)) { $path = ".\.env.example" }
    $line = Get-Content $path | Where-Object { $_ -match "^$Name=" } | Select-Object -First 1
    if (-not $line) { throw "$Name not found" }
    return $line.Substring($Name.Length + 1)
}

$serviceToken = Get-EnvValue "SERVICE_TOKEN"
$headers = @{ "X-Service-Token" = $serviceToken }

function Wait-Api {
    for ($i = 1; $i -le 60; $i++) {
        try {
            $health = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get
            if ($health.status -eq "ok") { return }
        }
        catch {
            Start-Sleep -Seconds 2
        }
    }
    docker compose ps
    docker compose logs --tail=120 api
    throw "API did not start in time"
}

function Get-MailTotal {
    $mailhog = Invoke-RestMethod -Uri "http://localhost:8025/api/v2/messages" -Method Get
    return [int]$mailhog.total
}

function Wait-MailTotal {
    param([int]$ExpectedTotal)
    for ($i = 1; $i -le 30; $i++) {
        $total = Get-MailTotal
        if ($total -ge $ExpectedTotal) { return $total }
        Start-Sleep -Seconds 2
    }
    docker compose ps
    docker compose logs --tail=160 worker
    throw "MailHog message count did not reach expected value"
}

function Wait-NotificationStatus {
    param([string]$NotificationId)
    for ($i = 1; $i -le 30; $i++) {
        $notification = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/notifications/$NotificationId" -Method Get -Headers $headers
        if ($notification.status -in @("sent", "skipped", "failed")) { return $notification.status }
        Start-Sleep -Seconds 2
    }
    throw "Notification status did not change in time"
}

Wait-Api
$beforeTotal = Get-MailTotal

$eventUserId = [guid]::NewGuid().ToString()
$eventPayload = @{
    event_type = "user_registered"
    user_id = $eventUserId
    template_id = "welcome"
    subject = "Welcome"
    context = @{}
} | ConvertTo-Json -Depth 10

$eventResponse = Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8000/api/v1/notifications/events" `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $eventPayload

$eventStatus = Wait-NotificationStatus $eventResponse.notification_id
if ($eventStatus -ne "sent") { throw "Event notification was not sent" }
$afterEventTotal = Wait-MailTotal ($beforeTotal + 1)

$broadcastUserId1 = [guid]::NewGuid().ToString()
$broadcastUserId2 = [guid]::NewGuid().ToString()
$broadcastPayload = @{
    user_ids = @($broadcastUserId1, $broadcastUserId2)
    template_id = "common"
    subject = "Weekly movies"
    context = @{
        title = "Weekly movies"
        text = "New movie list"
    }
} | ConvertTo-Json -Depth 10

$broadcastResponse = Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8000/api/v1/notifications/broadcast" `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $broadcastPayload

foreach ($notificationId in $broadcastResponse.notification_ids) {
    $status = Wait-NotificationStatus $notificationId
    if ($status -ne "sent") { throw "Broadcast notification was not sent" }
}
$afterBroadcastTotal = Wait-MailTotal ($afterEventTotal + 2)

$personalUserId = [guid]::NewGuid().ToString()
$personalPayload = @{
    items = @(
        @{
            user_id = $personalUserId
            context = @{
                text = "Personal movie recommendation"
                movie_title = "Blade Runner"
            }
        }
    )
    template_id = "personal"
    subject = "Personal recommendation"
    base_context = @{}
} | ConvertTo-Json -Depth 10

$personalResponse = Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8000/api/v1/notifications/personal" `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $personalPayload

foreach ($notificationId in $personalResponse.notification_ids) {
    $status = Wait-NotificationStatus $notificationId
    if ($status -ne "sent") { throw "Personal notification was not sent" }
}
$afterPersonalTotal = Wait-MailTotal ($afterBroadcastTotal + 1)

Write-Host "event_status: $eventStatus"
Write-Host "mailhog_before: $beforeTotal"
Write-Host "mailhog_after_event: $afterEventTotal"
Write-Host "mailhog_after_broadcast: $afterBroadcastTotal"
Write-Host "mailhog_after_personal: $afterPersonalTotal"
Write-Host "OK: event, broadcast and personal notification scenarios passed"