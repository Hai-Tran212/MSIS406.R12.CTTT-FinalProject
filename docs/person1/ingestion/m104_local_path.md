# M1-04 — H02 Silver to local ML comparison

Historical v3 command preparation from 17 November. Current v5/eval-only
bindings and expected counts are in the [H04 draft](../preparation/reproduction/h04_draft.md).
Keep the v3 commands below as history rather than substituting their paths
or old source identities for the delivered v5 run.

Owner: M1 (paths/runtime integration); ML implementation: M2.
Techniques: T07/T09 from the Combined plan. **Phase 1: input and command
wiring is prepared.** Preparation and comparison have not been executed
for this namespace; those commands belong to phase 2.

## Source, inputs and runtime

Run from the repository root containing `compose.yaml`. On M1 this is
`D:\tranh\Documents\Study\BigData\bigdata_project`. Compose mounts this
directory at `/workspace`; all CLI paths below remain repo-relative.

The integration baseline is `eeb9e52fda2f54159ddbbb61318c3c6cb597f908`.
Its ML/common code, ML configs, Compose and toolchain lock match M2 H01
commit `22a17ff81c27b2e9835fb1224aea52a7058fcdd0`. Commands record the
execution checkout's actual full Git SHA. Use committed execution code/config;
HEAD alone does not identify uncommitted changes to those files.

| Input | Existing location / use |
|---|---|
| H02 delivery metadata | `artifacts/handoffs/m1-h02-cohort-20261117/attempt-03/handoff.json` |
| Silver manifest | `artifacts/cohort-h02-v3-20261117/runs/run_id=cohort-h02-v3-20261117/stage=bronze_to_silver/attempt_id=01/manifest.json` |
| Silver directory | The manifest's `output_uri` followed by `/silver` |
| Preparation CLI | `src/models/prepare_training_data.py` |
| Comparison CLI | `src/models/run_als.py` |
| Preparation config | [evaluation_protocol.yaml](../../../configs/evaluation_protocol.yaml), including [project.yaml](../../../configs/project.yaml) and [data_contract.yaml](../../../configs/data_contract.yaml) |
| Comparison config | [als.yaml](../../../configs/als.yaml), including the same protocol and [popularity.yaml](../../../configs/popularity.yaml) |
| Runtime | [compose.yaml](../../../compose.yaml), [toolchain lock](../../../configs/toolchain.lock.json) and [Dockerfile](../../../docker/Dockerfile) |

Use the existing pinned image: Python 3.11.14, Java 11.0.29, Spark 3.5.3.
Compose declares `local[2]`, driver-memory setting `1g` and four shuffle
partitions. These are config values, not a new measurement of RAM usage.
Keep dynamic allocation disabled as required by the existing scorer.

The H02 manifest and Silver directory exist on M1. Other machines obtain
them from the final ZIP in [H02](h02_cohort_handoff.md), preserving relative
paths. The source archive inside H02 retains its separate H01 identity;
it is not the Git SHA of this current checkout. Reuse v3 Silver without
rerunning source sampling or ETL; its derived policy/parent-v2 lineage
remain documented in H02.

Existing H02 observations: 8,412 Silver events, 3,017 train interactions,
410 train users, 2,380 train items, 11 evaluation users and 975,800 scoring
pairs. These are input expectations, not new ML execution results.

## Phase 1 — bind paths and a fresh namespace

This block only reads metadata and sets shell variables. Run it in
PowerShell from the repository root. Both executable modules/configs exist;
preparing these commands does not depend on M2/M3 confirmation.

```powershell
$handoffRoot = 'artifacts/handoffs/m1-h02-cohort-20261117/attempt-03'
$handoff = Get-Content -Encoding UTF8 -LiteralPath "$handoffRoot/handoff.json" -Raw -ErrorAction Stop | ConvertFrom-Json
$silverManifest = $handoff.silver_manifest
$silver = Get-Content -Encoding UTF8 -LiteralPath $silverManifest -Raw -ErrorAction Stop | ConvertFrom-Json
$silverInput = "$($silver.output_uri)/silver"

$project = 'm1-m104-local'
$outputRoot = 'artifacts/m1-m104-local-20261117'
$runId = 'm1-h02-local-20261117'
$attemptId = '01'
$codeSha = (git rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Cannot identify execution source' }
$prepStage = "$outputRoot/run_id=$runId/stage=ml_preparation/attempt_id=$attemptId"
$comparisonStage = "$outputRoot/run_id=$runId/stage=als_development/attempt_id=$attemptId"

if (-not (Test-Path -LiteralPath $silverInput -PathType Container)) { throw 'H02 Silver is absent; extract the H02 data first' }
if ((Test-Path -LiteralPath $prepStage) -or (Test-Path -LiteralPath $comparisonStage)) { throw 'Attempt already exists; choose a new attemptId' }
```

Both proposed stage directories were absent at phase-1 preparation.
This setup creates neither. Keep old attempts unchanged. Retry with a fresh
attempt ID. If only comparison failed, retain the completed `$prepStage`
and change the comparison attempt ID instead of recomputing preparation.

## Phase 2 — commands ready for later execution

These commands are prepared, **not executed by phase 1**. Use the variables
above in the same PowerShell session. Start the existing Docker Linux runtime
before execution; [team setup](../../team_setup.md) describes building the
pinned image if absent. Each native command must exit 0 before continuing.
The CLIs retain their own existing guards and read-back behavior.

First consume the exact Silver directory and its upstream manifest:

```powershell
docker compose -p $project run --rm -T dev python -m models.prepare_training_data --input $silverInput --input-manifest $silverManifest --output $outputRoot --config configs/evaluation_protocol.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha --storage local
if ($LASTEXITCODE -ne 0) { throw 'Preparation failed; do not start comparison' }
```

Then pass the preparation attempt root and manifest to comparison:

```powershell
docker compose -p $project run --rm -T dev python -m models.run_als --input $prepStage --input-manifest "$prepStage/manifest.json" --output $outputRoot --config configs/als.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha --storage local
if ($LASTEXITCODE -ne 0) { throw 'Comparison failed; keep the attempt for diagnosis' }
```

`run_als` runs both ALS and weighted popularity. Keep existing UTC train
`[2019-10-01,2019-11-01)` and holdout `[2019-11-01,2019-11-15)`, weights
1/3/5/0, K=10, candidates/repeat policy and frozen evaluation population.
Current scoring is all train users: `410 * 2380 = 975800`, under the
unchanged 1,000,000-pair cap; 3,017 interactions are under 100,000.
No comparison-only caller change or serving export is needed for this input.

## Output locations for phase 3

These are expected phase-2 outputs, not existing results:

| Artifact | Location relative to the variables above |
|---|---|
| Preparation receipt and counts | `$prepStage/manifest.json` |
| Train tables, labels and mappings | Named in the preparation receipt's `outputs` |
| Comparison receipt, workload and timing | `$comparisonStage/manifest.json` |
| Both methods' metrics | `$comparisonStage/metrics.json` |
| Predictions and per-user metrics | Named in the comparison receipt's `outputs` |
| ALS model | `$comparisonStage/model` |

After phase 2, the existing read-back commands in
[H01](../../ml/h01_local_handoff.md) apply to `$prepStage` and
`$comparisonStage`. Phase 3 records executed commands/output references
for H04. MAP@10 and Recall@10 are the main results; catalog coverage stays
in existing outputs. Comparison `duration_seconds` covers both methods,
validation and I/O, not a separate timer for either model. Expected metric
values/tolerance are not invented in phase 1.

This phase adds command documentation only. Actual preparation/comparison,
M1-05 freeze and M1-06/H04 completion remain subsequent work.
