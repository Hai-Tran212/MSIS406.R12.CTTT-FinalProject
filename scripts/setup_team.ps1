# Bootstrap local checks. Cloud CLI installation is an explicit optional step.
[CmdletBinding()]
param([switch]$WithCloudCli)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    if ($WithCloudCli -and $env:OS -ne 'Windows_NT') {
        throw '-WithCloudCli supports Windows x64 only.'
    }
    if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
    & (Join-Path $PSScriptRoot 'verify.ps1') -Scope all -Build
    if ($WithCloudCli) {
        & powershell -NoProfile -ExecutionPolicy RemoteSigned -File scripts/install_cloud_cli.ps1
        if ($LASTEXITCODE -ne 0) { throw 'Google Cloud CLI installation failed.' }
    }
    Write-Output 'PASS: local setup. Record results in your member setup file; clean-clone and cloud acceptance remain separate.'
}
finally {
    Pop-Location
}
