# Install the pinned portable Windows CLI inside the ignored project .tools folder.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if ($env:OS -ne 'Windows_NT' -or -not [Environment]::Is64BitOperatingSystem) {
    throw 'This installer supports Windows x64. See docs/team_setup.md for other systems.'
}
$toolchain = Get-Content -Raw -LiteralPath (
    Join-Path $projectRoot 'configs/toolchain.lock.json'
) | ConvertFrom-Json
$toolsDirectory = Join-Path $projectRoot '.tools'
$sdkDirectory = Join-Path $toolsDirectory 'google-cloud-sdk'
$gcloudCommand = Join-Path $sdkDirectory 'bin/gcloud.cmd'
$bqCommand = Join-Path $sdkDirectory 'bin/bq.cmd'
$cliConfig = Join-Path $toolsDirectory 'gcloud-config'
New-Item -ItemType Directory -Force -Path $toolsDirectory, $cliConfig | Out-Null
$env:CLOUDSDK_CONFIG = $cliConfig
$env:CLOUDSDK_CORE_DISABLE_USAGE_REPORTING = 'true'
$env:CLOUDSDK_CORE_DISABLE_PROMPTS = 'true'
$env:CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK = 'true'
if (Test-Path -LiteralPath $sdkDirectory) {
    if (-not (Test-Path -LiteralPath $gcloudCommand)) {
        throw 'Existing SDK directory is incomplete. Inspect .tools/google-cloud-sdk before retrying.'
    }
    $installedVersion = (& $gcloudCommand version --format=json | ConvertFrom-Json).'Google Cloud SDK'
    if ($LASTEXITCODE -ne 0 -or $installedVersion -ne $toolchain.google_cloud_cli) {
        throw 'Existing SDK does not match the lock; inspect it instead of overwriting it.'
    }
    if (-not (Test-Path -LiteralPath $bqCommand)) {
        throw 'Existing SDK is missing bq. Restore the portable SDK as described in docs/team_setup.md.'
    }
    & $bqCommand version
    if ($LASTEXITCODE -ne 0) { throw 'Existing bq version check failed.' }
    Write-Output "Google Cloud CLI $installedVersion already installed."
    exit 0
}
$archive = Join-Path $toolsDirectory ('google-cloud-sdk-' + $toolchain.google_cloud_cli + '.zip')
if (-not (Test-Path -LiteralPath $archive)) {
    Write-Output ('Downloading official Google Cloud CLI ' + $toolchain.google_cloud_cli + '...')
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest -UseBasicParsing -Uri $toolchain.cloud_cli_windows.url -OutFile $archive
}
$actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash.ToLowerInvariant()
if ($actualHash -ne $toolchain.cloud_cli_windows.sha256) {
    throw 'Archive SHA-256 mismatch. No SDK will be extracted.'
}
Write-Output 'SHA-256 verified. Extracting portable SDK...'
Expand-Archive -LiteralPath $archive -DestinationPath $toolsDirectory
& $gcloudCommand version
if ($LASTEXITCODE -ne 0) { throw 'gcloud version check failed.' }
& $bqCommand version
if ($LASTEXITCODE -ne 0) { throw 'bq version check failed.' }
Write-Output 'Installed locally. Dot-source scripts/activate_tools.ps1 in each new terminal.'
