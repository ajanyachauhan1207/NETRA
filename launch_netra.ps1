$ErrorActionPreference = "SilentlyContinue"
$Root = "d:\netra"
$Url = "http://127.0.0.1:8000"
$HealthUrl = "$Url/health"

function Test-NetraHealth {
    try {
        $r = Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 2
        return ($r.StatusCode -eq 200)
    } catch {
        return $false
    }
}

if (-not (Test-NetraHealth)) {
    Set-Location $Root
    $dockerOk = $false
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        docker info --format "{{.ServerVersion}}" *> $null
        if ($LASTEXITCODE -eq 0) {
            $dockerOk = $true
        }
    }

    if ($dockerOk) {
        Start-Process -FilePath "docker" -ArgumentList "compose up -d" -WorkingDirectory $Root -WindowStyle Hidden
    } else {
        $py = Join-Path $Root ".venv\Scripts\python.exe"
        if (-not (Test-Path $py)) { $py = "python" }
        Start-Process -FilePath $py -ArgumentList "-m uvicorn api.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory $Root -WindowStyle Hidden
    }

    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Milliseconds 700
        if (Test-NetraHealth) { break }
    }
}

$edgePaths = @(
    "$env:ProgramFiles (x86)\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
)
$chromePaths = @(
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "$env:ProgramFiles (x86)\Google\Chrome\Application\chrome.exe"
)

$browser = ($edgePaths + $chromePaths | Where-Object { Test-Path $_ } | Select-Object -First 1)
if ($browser) {
    Start-Process -FilePath $browser -ArgumentList "--app=$Url"
} else {
    Start-Process $Url
}
