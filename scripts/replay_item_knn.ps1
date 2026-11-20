# Run from a clean receiver containing Git source and three data overlays.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$CodeSha,
    [Parameter(Mandatory=$true)][string]$ExpectedManifest,
    [Parameter(Mandatory=$true)][string]$DeliveryManifest,
    [string]$RunId = 'm3-itemknn-v5-replay',
    [string]$AttemptId = '01'
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$delivery = Get-Content -Raw -Encoding UTF8 -LiteralPath $DeliveryManifest | ConvertFrom-Json
if ($CodeSha -ne $delivery.execution_source_sha) { throw 'Use the declared producer source SHA.' }
if ((& git rev-parse HEAD) -ne $CodeSha) { throw 'Checkout the exact execution SHA in a separate receiver.' }
python scripts/verify_item_knn_delivery.py --root . --manifest $DeliveryManifest
if ($LASTEXITCODE -ne 0) { throw 'Delivery verification failed.' }
$prep = 'artifacts/m2-h03-v5-20261119/run_id=m2-h03-v5-20261119/stage=ml_preparation/attempt_id=01'
$output = 'artifacts/' + $RunId
$actual = $output + '/run_id=' + $RunId + '/stage=item_knn_development/attempt_id=' + $AttemptId + '/manifest.json'
if (Test-Path -LiteralPath $output) { throw 'Use a fresh run/output namespace.' }
New-Item -ItemType Directory -Path $output | Out-Null
$records = @()
function Run-Stage {
    param([string]$Step, [string[]]$StageArguments)
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $started = [DateTime]::UtcNow.ToString('o')
    $savedPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & docker compose -p $RunId run --rm -T -e PYTHONDONTWRITEBYTECODE=1 dev @StageArguments *> ($output + '/' + $Step + '.log')
        $commandExit = $LASTEXITCODE
    }
    finally { $ErrorActionPreference = $savedPreference }
    $timer.Stop()
    $script:records += [ordered]@{
        step = $Step
        started_at_utc = $started
        argv = @('docker','compose','-p',$RunId,'run','--rm','-T','-e','PYTHONDONTWRITEBYTECODE=1','dev') + $StageArguments
        duration_seconds = $timer.Elapsed.TotalSeconds
        exit_code = $commandExit
    }
    $script:records | ConvertTo-Json -Depth 8 | Set-Content -Encoding UTF8 -LiteralPath ($output + '/commands.json')
    if ($commandExit -ne 0) { throw ('Replay stage ' + $Step + ' failed; retain attempt/logs and use a new run ID.') }
}
Run-Stage -Step producer -StageArguments @('python','-m','models.run_item_knn','--input',$prep,'--input-manifest',($prep+'/manifest.json'),'--output',$output,'--config','configs/item_knn.yaml','--run-id',$RunId,'--attempt-id',$AttemptId,'--code-sha',$CodeSha)
Run-Stage -Step readback -StageArguments @('python','-m','models.read_item_knn','--manifest',$actual,'--output',($output+'/owner-readback.json'))
Run-Stage -Step comparison -StageArguments @('python','scripts/compare_item_knn_runs.py','--expected',$ExpectedManifest,'--actual',$actual,'--output',($output+'/rerun-comparison.json'))
Write-Output 'PASS: local producer/read-back/comparison. M3 must review and issue its own ACK.'
