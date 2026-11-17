# No Python, Java, Spark, Docker or cloud access required.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$requiredFiles = @(
    'AGENTS.md', '.dockerignore', 'scripts/verify.ps1', 'docs/agent_workflow.md',
    'README.md', '.gitignore', '.env.example', 'configs/project.yaml',
    'configs/data_contract.yaml', 'scripts/validate_fixture.py', 'src/common/manifest.py',
    'tests/fixtures/bronze_contract_cases.csv', 'tests/fixtures/bronze_expected.json',
    'requirements.txt', 'requirements/common.in', 'requirements/common.txt',
    '.vscode/settings.json',
    'docs/team_sync.md', 'docs/environment.lock.md', 'docs/milestones.yaml',
    'docs/access_matrix.md', 'docs/repository_setup.md', 'docs/decision_log.md',
    'docs/setup_verification/member_1.md', 'docs/setup_verification/member_2.md',
    'docs/setup_verification/member_3.md', 'contracts/README.md',
    'contracts/stage_manifest.template.json', 'tests/fixtures/README.md'
    'docs/README.md', 'docs/person1/README.md',
    'docs/person1/setup/local_setup_result.md',
    'docs/person1/setup/dependencies.md',
    'docs/person1/ingestion/runbook.md', 'docs/person1/ingestion/phase0_results.md',
    'docs/person1/evidence/phase0-profile.json',
    'docs/person1/ingestion/phase1_results.md',
    'docs/person1/evidence/phase1-validation.json'
)
foreach ($relativePath in $requiredFiles) {
    if (-not (Test-Path -LiteralPath (Join-Path $projectRoot $relativePath) -PathType Leaf)) {
        throw "Missing file: $relativePath"
    }
}
$missingLinks = @()
# Include new shared docs before staging, but honor Git ignores for personal plans.
$documentPaths = & git -C $projectRoot -c core.quotepath=false ls-files --cached --others --exclude-standard -- '*.md'
if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate repository Markdown files with Git.' }
$documents = @($documentPaths | Sort-Object -Unique | ForEach-Object {
    $fullPath = Join-Path $projectRoot $_
    if (Test-Path -LiteralPath $fullPath -PathType Leaf) { Get-Item -LiteralPath $fullPath }
})
foreach ($document in $documents) {
    $content = Get-Content -Raw -Encoding UTF8 -LiteralPath $document.FullName
    foreach ($match in [regex]::Matches($content, '\[[^\]]*\]\(([^)\r\n]+)\)')) {
        $target = $match.Groups[1].Value.Trim().Trim('<', '>')
        if ($target -match '^[a-zA-Z][a-zA-Z0-9+.-]*:' -or $target.StartsWith('#')) {
            continue
        }
        $target = [Uri]::UnescapeDataString(($target -split '#', 2)[0])
        if ($target -and -not (Test-Path -LiteralPath (Join-Path $document.DirectoryName $target))) {
            $missingLinks += ($document.Name + ' -> ' + $target)
        }
    }
}
if ($missingLinks.Count -gt 0) {
    throw ('Broken local links: ' + ($missingLinks -join '; '))
}
Get-Content -Raw -Encoding UTF8 -LiteralPath (
    Join-Path $projectRoot 'contracts/stage_manifest.template.json'
) | ConvertFrom-Json | Out-Null
Get-Content -Raw -Encoding UTF8 -LiteralPath (
    Join-Path $projectRoot 'configs/toolchain.lock.json'
) | ConvertFrom-Json | Out-Null
Write-Output 'PASS: required scaffold files, local Markdown links and manifest JSON syntax.'
Write-Output 'Runtime versions, YAML semantics, business fixtures and cloud readiness are not verified here.'
