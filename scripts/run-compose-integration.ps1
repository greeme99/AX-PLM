param(
    [switch]$KeepRunning
)

$ErrorActionPreference = 'Stop'
$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$composeFile = Join-Path $workspace 'deploy/compose.yml'
$resultsDir = Join-Path $workspace 'test-results'
$projectName = 'axplm-smoke-' + $PID + '-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$composeArgs = @('compose', '-f', $composeFile, '-p', $projectName)
$started = $false
$portVariables = @('AXPLM_KEYCLOAK_HOST_PORT', 'AXPLM_API_HOST_PORT', 'AXPLM_WEB_HOST_PORT', 'VITE_KEYCLOAK_URL')
$previousPorts = @{}
$assignedPorts = @()

function Get-FreeTcpPort {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    try {
        $listener.Start()
        return $listener.LocalEndpoint.Port
    } finally {
        $listener.Stop()
    }
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker CLI가 없습니다. Docker Engine/Compose가 있는 환경에서 이 스크립트를 다시 실행하세요.'
}

New-Item -ItemType Directory -Path $resultsDir -Force | Out-Null

try {
    foreach ($name in $portVariables) {
        $previousPorts[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        if ($name -ne 'VITE_KEYCLOAK_URL') {
            do { $port = Get-FreeTcpPort } while ($assignedPorts -contains $port)
            $assignedPorts += $port
            [Environment]::SetEnvironmentVariable($name, [string]$port, 'Process')
        }
    }
    $env:VITE_KEYCLOAK_URL = 'http://localhost:' + $env:AXPLM_KEYCLOAK_HOST_PORT
    & docker @composeArgs config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Compose 설정 검증 실패' }

    $started = $true
    & docker @composeArgs up --build -d
    if ($LASTEXITCODE -ne 0) { throw 'Compose 서비스 시작 실패' }

    $resultPath = Join-Path $resultsDir 'compose-integration-result.txt'
    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & docker @composeArgs exec -T api python /app/scripts/compose_smoke.py 2>&1 |
            Tee-Object -FilePath $resultPath
        $smokeExitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previousErrorActionPreference
    }
    if ($smokeExitCode -ne 0) { throw 'PostgreSQL·Keycloak·MinIO·ClamAV·NATS·OpenSearch 통합시험 실패' }

    Write-Output "통합시험 통과. 결과: $resultPath"
    if ($KeepRunning) {
        Write-Output "Web: http://localhost:$env:AXPLM_WEB_HOST_PORT"
        Write-Output "API: http://localhost:$env:AXPLM_API_HOST_PORT/docs"
        Write-Output "Keycloak: $env:VITE_KEYCLOAK_URL"
    }
} catch {
    if ($started) {
        $logPath = Join-Path $resultsDir 'compose-integration-logs.txt'
        & docker @composeArgs logs --no-color 2>&1 | Out-File -LiteralPath $logPath -Encoding utf8
        Write-Warning "컨테이너 로그: $logPath"
    }
    throw
} finally {
    if ($started -and -not $KeepRunning) {
        & docker @composeArgs down --volumes --remove-orphans
    }
    foreach ($name in $portVariables) {
        [Environment]::SetEnvironmentVariable($name, $previousPorts[$name], 'Process')
    }
}
