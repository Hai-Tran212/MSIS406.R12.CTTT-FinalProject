# Integration checks for host tooling. Uses an isolated tiny Git repo and fake Docker.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$tempBase = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$sandbox = Join-Path $tempBase ('bigdata-harness-' + [guid]::NewGuid().ToString('N'))
$global:projectHarnessDockerCalls = New-Object 'System.Collections.Generic.List[string]'
$global:projectHarnessFailOn = ''
$global:projectHarnessDockerOS = 'linux'
$script:assertions = 0

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw $Message }
    $script:assertions++
}

function Assert-Fails {
    param([scriptblock]$Action, [string]$Pattern)
    try { & $Action | Out-Null }
    catch {
        Assert-True ($_.Exception.Message -like $Pattern) "Unexpected failure: $($_.Exception.Message)"
        return
    }
    throw "Expected failure matching: $Pattern"
}

function docker {
    $call = $args -join ' '
    $global:projectHarnessDockerCalls.Add($call)
    Set-Variable -Name LASTEXITCODE -Scope 1 -Value 0
    if ($global:projectHarnessFailOn -and $call -like $global:projectHarnessFailOn) {
        Set-Variable -Name LASTEXITCODE -Scope 1 -Value 7
        return
    }
    switch ($call) {
        'compose version --short' { '5.6.1' }
        'info --format {{.OSType}}' { $global:projectHarnessDockerOS }
        'compose config --images' { 'test-runtime:local' }
        'image inspect test-runtime:local --format {{.Id}}' { 'sha256:stub' }
    }
}

try {
    New-Item -ItemType Directory -Path $sandbox | Out-Null
    Push-Location $projectRoot
    try {
        $files = & git -c core.quotepath=false ls-files --cached --others --exclude-standard
        if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate shared files for tooling checks.' }
        foreach ($relative in ($files | Sort-Object -Unique)) {
            if (-not (Test-Path -LiteralPath $relative -PathType Leaf)) { continue }
            if ((Get-Item -LiteralPath $relative -Force).Length -gt 2MB) {
                throw "Unexpected large shared file in tooling fixture: $relative"
            }
            $target = Join-Path $sandbox $relative
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
            # Real links are checked by the repo job. Minimal test docs let module
            # absence tests move suites without introducing unrelated broken links.
            if ([IO.Path]::GetExtension($relative) -eq '.md') {
                Set-Content -LiteralPath $target -Value '# Host-tooling test document'
            }
            else { Copy-Item -LiteralPath $relative -Destination $target }
        }
    }
    finally { Pop-Location }
    & git init --quiet $sandbox
    if ($LASTEXITCODE -ne 0) { throw 'Cannot initialize tooling fixture repo.' }
    $check = Join-Path $sandbox 'scripts/check_repository.ps1'
    $verify = Join-Path $sandbox 'scripts/verify.ps1'

    # A personal ignored Markdown file must not change repository acceptance.
    Set-Content -LiteralPath (Join-Path $sandbox 'End_to_End_Project_Plan.md') -Value '[broken](missing-personal.md)'
    & $check | Out-Null
    $script:assertions++

    # New shared documents must be checked before git add.
    $badDoc = Join-Path $sandbox 'docs/harness-broken.md'
    Set-Content -LiteralPath $badDoc -Value '[broken](missing-shared.md)'
    Assert-Fails { & $check } '*Broken local links*missing-shared.md*'
    Remove-Item -LiteralPath $badDoc

    & $verify -Scope repo | Out-Null
    Assert-True ($global:projectHarnessDockerCalls.Count -eq 0) 'Repository scope must not call Docker.'
    Assert-Fails { & $verify -Scope repo -Build } '*-Build requires a runtime scope*'

    # Hide any future real ML tests inside the disposable fixture only.
    $modelTests = Join-Path $sandbox 'tests/models'
    if (Test-Path -LiteralPath $modelTests) {
        $personal = Join-Path $sandbox '.personal'
        New-Item -ItemType Directory -Force -Path $personal | Out-Null
        $destination = Join-Path $personal 'models'
        $sandboxPrefix = [IO.Path]::GetFullPath($sandbox) + [IO.Path]::DirectorySeparatorChar
        if (-not [IO.Path]::GetFullPath($modelTests).StartsWith($sandboxPrefix, [StringComparison]::OrdinalIgnoreCase) -or
            -not [IO.Path]::GetFullPath($destination).StartsWith($sandboxPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw 'Refusing to move tests outside the temporary fixture.'
        }
        Move-Item -LiteralPath $modelTests -Destination $destination
    }
    Assert-Fails { & $verify -Scope ml } "*requires Python tests in tests/models*"
    Assert-True ($global:projectHarnessDockerCalls.Count -eq 0) 'Missing module tests must fail before runtime checks.'
    New-Item -ItemType Directory -Path $modelTests | Out-Null
    Set-Content -LiteralPath (Join-Path $modelTests 'test_scope.py') -Value '# Scope selection fixture; fake Docker does not execute Python.'

    & $verify -Scope ml | Out-Null
    Assert-True (($global:projectHarnessDockerCalls | Where-Object { $_ -like '*pytest -q*tests/models*' }).Count -eq 1) 'ML scope must select its tests.'
    Assert-True (($global:projectHarnessDockerCalls | Where-Object { $_ -like '*pytest --collect-only*tests/models' }).Count -eq 1) 'ML scope must check that its own suite collects tests.'
    Assert-True (-not ($global:projectHarnessDockerCalls | Where-Object { $_ -like '*compose build*' })) 'Verification must not build without -Build.'

    $global:projectHarnessDockerCalls.Clear()
    $global:projectHarnessFailOn = '*--collect-only*'
    Assert-Fails { & $verify -Scope ml } '*Docker check failed (exit 7)*'
    Assert-True (-not ($global:projectHarnessDockerCalls | Where-Object { $_ -like '*run*quality' })) 'Failed role collection must stop verification.'

    $global:projectHarnessDockerCalls.Clear()
    $global:projectHarnessFailOn = '*run*quality'
    Assert-Fails { & $verify -Scope all } '*Docker check failed (exit 7)*'
    Assert-True (-not ($global:projectHarnessDockerCalls | Where-Object { $_ -like '*spark-test*' -or $_ -like '*pytest*' })) 'A failed quality check must stop later checks.'

    $global:projectHarnessDockerCalls.Clear()
    $global:projectHarnessFailOn = '*pytest*'
    Assert-Fails { & $verify -Scope all } '*Docker check failed (exit 7)*'

    $global:projectHarnessDockerCalls.Clear()
    $global:projectHarnessFailOn = ''
    $global:projectHarnessDockerOS = 'windows'
    Assert-Fails { & $verify -Scope all } '*Linux containers*'
    Assert-True (-not ($global:projectHarnessDockerCalls | Where-Object { $_ -like '*compose run*' })) 'Wrong container OS must stop runtime execution.'

    $global:projectHarnessDockerOS = 'linux'
    $global:projectHarnessDockerCalls.Clear()
    $global:projectHarnessFailOn = 'compose build dev'
    Assert-Fails { & $verify -Scope all -Build } '*Docker check failed (exit 7)*'
    Assert-True (-not ($global:projectHarnessDockerCalls | Where-Object { $_ -like '*compose run*' })) 'A failed build must stop runtime checks.'

    $global:projectHarnessDockerCalls.Clear()
    $global:projectHarnessFailOn = ''
    & $verify -Scope all -Build | Out-Null
    Assert-True ($global:projectHarnessDockerCalls.Contains('compose build dev')) '-Build must build dev.'
    Assert-True (($global:projectHarnessDockerCalls | Where-Object { $_ -like '*pytest*no:cacheprovider tests' }).Count -eq 1) 'All scope must discover all Python tests.'

    # Bootstrap must preserve personal configuration and keep cloud opt-in.
    $envPath = Join-Path $sandbox '.env'
    Set-Content -LiteralPath $envPath -Value 'PERSONAL_SENTINEL=keep'
    $setup = Join-Path $sandbox 'scripts/setup_team.ps1'
    $savedOS = $env:OS
    $global:projectHarnessDockerCalls.Clear()
    try {
        $env:OS = 'unsupported-harness-test'
        Assert-Fails { & $setup -WithCloudCli } '*Windows x64 only*'
        Assert-True ($global:projectHarnessDockerCalls.Count -eq 0) 'Unsupported cloud setup must fail before building.'
    }
    finally { $env:OS = $savedOS }
    & $setup | Out-Null
    Assert-True ((Get-Content -Raw -LiteralPath $envPath).Trim() -eq 'PERSONAL_SENTINEL=keep') 'Setup must preserve an existing .env.'
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $sandbox '.tools'))) 'Default setup must not install cloud tools.'
    Remove-Item -LiteralPath $envPath -Force
    & $setup | Out-Null
    Assert-True ((Get-Content -Raw -LiteralPath $envPath) -eq (Get-Content -Raw -LiteralPath (Join-Path $sandbox '.env.example'))) 'Setup must create .env from the example when missing.'
    Write-Output "PASS: $script:assertions host-tooling assertions; no real Docker/cloud calls."
}
finally {
    # Delete only this uniquely named direct child of the OS temporary directory.
    $resolved = [IO.Path]::GetFullPath($sandbox)
    if ((Split-Path -Parent $resolved).TrimEnd('\', '/') -ne $tempBase.TrimEnd('\', '/') -or
        (Split-Path -Leaf $resolved) -notlike 'bigdata-harness-*') {
        throw "Refusing cleanup outside the tooling temporary directory: $resolved"
    }
    if (Test-Path -LiteralPath $resolved) { Remove-Item -LiteralPath $resolved -Recurse -Force }
    Remove-Variable -Name projectHarnessDockerCalls, projectHarnessFailOn, projectHarnessDockerOS -Scope Global -ErrorAction SilentlyContinue
}
