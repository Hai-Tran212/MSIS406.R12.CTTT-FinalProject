# Run from a normal Windows PowerShell terminal with RemoteSigned for this process.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    $lock = Get-Content -Raw -LiteralPath 'configs/toolchain.lock.json' | ConvertFrom-Json
    foreach ($tool in @('git', 'docker')) {
        if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
            throw "Install $tool first, then retry. See docs/team_setup.md."
        }
    }
    $gitVersion = & git --version
    if ($LASTEXITCODE -ne 0) { throw 'Git is unavailable.' }
    if ($gitVersion -notmatch '(\d+\.\d+\.\d+)') { throw 'Cannot read Git version.' }
    if ([version]$Matches[1] -lt [version]$lock.minimum_git) { throw 'Git is too old.' }
    $composeVersion = & docker compose version --short
    if ($LASTEXITCODE -ne 0 -or $composeVersion -notmatch '(\d+\.\d+\.\d+)') {
        throw 'Docker Compose is unavailable.'
    }
    if ([version]$Matches[1] -lt [version]$lock.minimum_compose) { throw 'Compose is too old.' }
    $dockerOS = & docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -ne 0 -or $dockerOS -ne 'linux') {
        throw 'Start Docker Desktop using Linux containers before retrying.'
    }
    if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
    & powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/install_cloud_cli.ps1
    if ($LASTEXITCODE -ne 0) { throw 'Google Cloud CLI installation failed.' }
    & docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
    & docker compose build
    if ($LASTEXITCODE -ne 0) { throw 'Container build failed.' }
    foreach ($service in @('quality', 'spark-test', 'test')) {
        & docker compose run --rm $service
        if ($LASTEXITCODE -ne 0) { throw "Service check failed: $service" }
    }
    & powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/check_repository.ps1
    if ($LASTEXITCODE -ne 0) { throw 'Repository check failed.' }
    Write-Output 'PASS: shared local setup. Cloud sign-in, IAM and remote Dataproc verification remain separate.'
}
finally {
    Pop-Location
}
