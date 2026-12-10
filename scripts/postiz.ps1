# Start or stop the self-hosted Postiz that `studio publish` posts through.
#   .\scripts\postiz.ps1 up | down | status
param([ValidateSet('up', 'down', 'status')][string]$Action = 'status')

$ErrorActionPreference = 'Stop'
$home_dir = Join-Path $env:USERPROFILE 'tools\postiz'
$pid_file = Join-Path $env:LOCALAPPDATA 'postiz-keepalive.pid'
$local_url = 'http://localhost:4007'

function Get-KeepAlive {
    if (-not (Test-Path $pid_file)) { return $null }
    Get-Process -Id ([int](Get-Content $pid_file)) -ErrorAction SilentlyContinue |
        Where-Object ProcessName -eq 'wsl'
}

function Test-Postiz {
    try { (Invoke-WebRequest -Uri $local_url -UseBasicParsing -TimeoutSec 5).StatusCode -lt 500 }
    catch { $false }
}

function Invoke-Compose {
    Push-Location $home_dir
    # docker prints progress on stderr, which must not count as a failure.
    $ErrorActionPreference = 'Continue'
    try { & docker compose @args } finally { Pop-Location }
    if ($LASTEXITCODE -ne 0) { throw "docker compose $args failed ($LASTEXITCODE)" }
}

if ($Action -eq 'up') {
    # WSL stops an idle distribution, and the containers with it, so hold it open.
    if (-not (Get-KeepAlive)) {
        $keep = Start-Process wsl.exe -ArgumentList '-d', 'Debian', '--exec', 'sleep', 'infinity' -WindowStyle Hidden -PassThru
        Set-Content -Path $pid_file -Value $keep.Id -Encoding ascii
    }
    Invoke-Compose up -d postiz
    $deadline = (Get-Date).AddMinutes(6)
    while (-not (Test-Postiz)) {
        if ((Get-Date) -gt $deadline) { throw "Postiz did not answer at $local_url within 6 minutes" }
        Start-Sleep -Seconds 5
    }
    "Postiz is up at $local_url"
}
elseif ($Action -eq 'down') {
    # 'down' keeps your account and uploads (volumes) but stops the containers from restarting by themselves.
    Invoke-Compose down
    $keep = Get-KeepAlive
    if ($keep) { Stop-Process -Id $keep.Id -Confirm:$false }
    Remove-Item $pid_file -ErrorAction SilentlyContinue
    'Postiz is stopped; your account and uploads are kept'
}
else {
    if (Test-Postiz) { "Postiz is up at $local_url" } else { 'Postiz is not running' }
}
