# Dot-source this file: . ./scripts/activate_tools.ps1
# Changes only the current terminal; does not edit the user/system PATH.
$projectRoot = Split-Path -Parent $PSScriptRoot
$sdkBin = Join-Path $projectRoot '.tools/google-cloud-sdk/bin'
if (-not (Test-Path -LiteralPath (Join-Path $sdkBin 'gcloud.cmd'))) {
    throw 'Run scripts/install_cloud_cli.ps1 first.'
}
$env:PATH = $sdkBin + [IO.Path]::PathSeparator + $env:PATH
$env:CLOUDSDK_CONFIG = Join-Path $projectRoot '.tools/gcloud-config'
$env:CLOUDSDK_CORE_DISABLE_USAGE_REPORTING = 'true'
$env:CLOUDSDK_COMPONENT_MANAGER_DISABLE_UPDATE_CHECK = 'true'
Write-Output 'Project Google Cloud CLI activated for this terminal; no account is signed in automatically.'
