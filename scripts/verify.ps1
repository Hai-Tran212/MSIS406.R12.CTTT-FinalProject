# Read-only checks; -Build explicitly permits building the pinned local image.
[CmdletBinding()]
param(
    [ValidateSet('repo', 'data', 'ml', 'analytics', 'serving', 'all')]
    [string]$Scope = 'all',
    [switch]$Build
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot

function Invoke-DockerCheck {
    param([string[]]$Arguments)
    & docker @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Docker check failed (exit $LASTEXITCODE): docker $($Arguments -join ' ')"
    }
}

Push-Location $projectRoot
try {
    if ($Scope -eq 'repo' -and $Build) { throw '-Build requires a runtime scope.' }
    & (Join-Path $PSScriptRoot 'check_repository.ps1')
    if ($Scope -eq 'repo') {
        Write-Output 'PASS: repository scope only; runtime/modules/cloud were not checked.'
        return
    }

    $testPaths = switch ($Scope) {
        'all'       { @('tests') }
        'data'      { @('tests/environment', 'tests/contracts', 'tests/ingestion', 'tests/processing') }
        'ml'        { @('tests/environment', 'tests/contracts', 'tests/models') }
        'analytics' { @('tests/environment', 'tests/contracts', 'tests/features') }
        'serving'   { @('tests/environment', 'tests/contracts', 'tests/serving') }
    }
    foreach ($path in $testPaths) {
        if (-not (Test-Path -LiteralPath $path -PathType Container) -or
            -not (Get-ChildItem -LiteralPath $path -Recurse -File -Filter 'test_*.py')) {
            throw "Scope '$Scope' requires Python tests in $path; implement them before claiming verification."
        }
    }

    # Recognize Docker Desktop per-user installs without changing persistent PATH.
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        $candidates = @()
        if ($env:LOCALAPPDATA) {
            $candidates += Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin'
        }
        if ($env:ProgramFiles) {
            $candidates += Join-Path $env:ProgramFiles 'Docker/Docker/resources/bin'
        }
        foreach ($directory in $candidates) {
            if (Test-Path -LiteralPath (Join-Path $directory 'docker.exe')) {
                $env:PATH = $directory + [IO.Path]::PathSeparator + $env:PATH
                break
            }
        }
    }
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker CLI not found. Install/start Docker Desktop; see docs/team_setup.md.'
    }
    $lock = Get-Content -Raw -LiteralPath 'configs/toolchain.lock.json' | ConvertFrom-Json
    $gitVersion = & git --version
    if ($LASTEXITCODE -ne 0 -or $gitVersion -notmatch '(\d+\.\d+\.\d+)' -or
        [version]$Matches[1] -lt [version]$lock.minimum_git) {
        throw 'Git is unavailable or older than the toolchain minimum.'
    }
    $composeVersion = & docker compose version --short
    if ($LASTEXITCODE -ne 0 -or $composeVersion -notmatch '(\d+\.\d+\.\d+)' -or
        [version]$Matches[1] -lt [version]$lock.minimum_compose) {
        throw 'Docker Compose is unavailable or older than the toolchain minimum.'
    }
    $dockerOS = & docker info --format '{{.OSType}}'
    if ($LASTEXITCODE -ne 0 -or $dockerOS -ne 'linux') {
        throw 'Start Docker with Linux containers before verification.'
    }
    Invoke-DockerCheck -Arguments @('compose', 'config', '--quiet')
    if ($Build) {
        Invoke-DockerCheck -Arguments @('compose', 'build', 'dev')
    }
    else {
        $images = & docker compose config --images
        if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve the Compose runtime image.' }
        foreach ($runtimeImage in ($images | Sort-Object -Unique)) {
            & docker image inspect $runtimeImage --format '{{.Id}}'
            if ($LASTEXITCODE -ne 0) {
                throw 'Runtime image missing; run setup_team.ps1 or verify.ps1 -Build.'
            }
        }
        if (-not $images) { throw 'Compose declares no runtime image.' }
    }
    # Shared tests must not mask an empty new role suite (pytest exit 5).
    if ($Scope -in @('ml', 'analytics', 'serving')) {
        $roleTests = $testPaths[-1]
        Invoke-DockerCheck -Arguments @('compose', 'run', '--rm', '-T', 'dev', 'pytest', '--collect-only', '-q', '-p', 'no:cacheprovider', $roleTests)
    }
    Invoke-DockerCheck -Arguments @('compose', 'run', '--rm', '-T', 'quality')
    # The smoke pins actual versions as well as worker and Parquet behavior.
    Invoke-DockerCheck -Arguments @('compose', 'run', '--rm', '-T', 'spark-test')
    Invoke-DockerCheck -Arguments (@('compose', 'run', '--rm', '-T', 'dev', 'pytest', '-q', '-p', 'no:cacheprovider') + $testPaths)
    Write-Output "PASS: local scope '$Scope'. Cloud, full-source runs and human contract acceptance remain separate."
}
finally {
    Pop-Location
}
