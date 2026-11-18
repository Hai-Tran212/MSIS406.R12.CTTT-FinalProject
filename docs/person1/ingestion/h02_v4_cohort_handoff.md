# H02 v4 — expanded development cohort

Owner: M1. Consumers: M2 (preparation/comparison), M3 (analysis/reproduction).
Tasks: M1-02/M1-03 and input wiring for M1-04; techniques T01/T02/T07.
Base: `6c77ea1b70cf3d20fc4fd5e99369a4330820bc57`, including M2 eval-only mode.

## Declaration before extraction — 18 November 2026

The user authorized execution of the cohort-expansion plan after receiving
the M2 eval-only delivery. This declaration fixes the selection and budget
before v4 labels, readiness or model results are inspected. It records the
execution choice, not an acknowledgement by M2/M3 or quality acceptance.

| Setting | V4 execution policy |
|---|---|
| Config | `configs/cohort_h02_v4.yaml` |
| Selection | `pmod(xxhash64(canonical_BIGINT_user_as_string), 2000)` in `[0,500,1000]` |
| Rate | 3/2000 = 0.15%, ten times v2's 3/20000 |
| Inputs | Original `data/raw/2019-Oct.csv` and `data/raw/2019-Nov.csv` |
| Development window | `[2019-10-01,2019-11-15)` UTC, complete retained-user history |
| Planning population | About 100 eligible users; not a statistical minimum or a label filter |
| Event bound | 200,000 selected/Silver events before downstream processing/preflight; no row truncation |
| Train interaction cap | 100,000, unchanged |
| Scoring cap | 1,000,000 `evaluation_users * candidate_items`, unchanged |
| ML config | `configs/als_eval_only.yaml`; all frozen evaluation users and full train catalog |
| Runtime | Existing pinned image, local[2], driver-memory setting 1g, shuffle 4; one Spark job at a time |
| Resource observation | Docker capacity about 8.22 GB; driver setting is not a total RAM cap |
| Timing budget | Plan for a scan on the order of prior 39–46 minutes; inspect if it exceeds 90 minutes, without publishing incomplete output |
| Coverage | Record all dates/event types/categories/activity and cold/excluded counts; compare with v3, without claiming representativeness |

V4 contains all v2/v3 users by its hash predicate. The sampler scans both
original sources and retains every event of each selected user in the window.
Source identity uses size/mtime; selected CSV/Parquet use SHA-256. Scanning
timestamps outside the window to filter them is not final-test evaluation.

Use the existing sampler, Silver pipeline, M2 readiness and EDA. Do not add
a sampler/scorer/runner or change historical policies, ML parameters, caps,
windows, candidates, eligibility, serving or raw files.

## Run identities and direct commands

Run from the repository root containing `compose.yaml`; Compose mounts it at
`/workspace`. These namespaces are fresh for this extraction, not old attempts:

```powershell
$project = 'm1-h02-v4-20261118'
$codeSha = '6c77ea1b70cf3d20fc4fd5e99369a4330820bc57'
$taskRoot = 'artifacts/cohort-h02-v4-20261118'
$maxEvents = 200000

docker compose -p $project run --rm -T dev python scripts/build_job_package.py --output "$taskRoot/package"
if ($LASTEXITCODE -ne 0) { throw 'Package failed' }
docker compose -p $project run --rm -T dev python -m ingestion.build_samples --mode cohort --input data/raw/2019-Oct.csv data/raw/2019-Nov.csv --output data/samples --config configs/cohort_h02_v4.yaml --run-id dev-cohort-h02-v4-20261118 --attempt-id 01
if ($LASTEXITCODE -ne 0) { throw 'Cohort failed' }

$selectionPath = 'data/samples/run_id=dev-cohort-h02-v4-20261118/stage=development_cohort/attempt_id=01/manifest.json'
$selection = Get-Content -Encoding UTF8 -LiteralPath $selectionPath -Raw | ConvertFrom-Json
if ($selection.counts.sample_events -gt $maxEvents) { throw 'Event budget exceeded; do not truncate histories' }
$csvInputs = @($selection.output_checksums | ForEach-Object { $_.uri })
docker compose -p $project run --rm -T dev python -m processing.bronze_to_silver --input @csvInputs --input-manifest $selectionPath --output "$taskRoot/runs" --config configs/data_contract.yaml --run-id cohort-h02-v4-20261118 --attempt-id 01 --code-sha $codeSha --python-package "$taskRoot/package/project.zip"
if ($LASTEXITCODE -ne 0) { throw 'Silver failed' }

$silverStage = "$taskRoot/runs/run_id=cohort-h02-v4-20261118/stage=bronze_to_silver/attempt_id=01"
docker compose -p $project run --rm -T dev python -m common.manifest --manifest "$silverStage/manifest.json"
if ($LASTEXITCODE -ne 0) { throw 'Silver manifest failed' }
docker compose -p $project run --rm -T dev python scripts/check_ml_readiness.py --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als_eval_only.yaml --serving-config configs/serving.yaml --max-events $maxEvents --output "$taskRoot/readiness.json"
if ($LASTEXITCODE -ne 0) { throw 'Readiness inspection failed' }
docker compose -p $project run --rm -T dev python scripts/profile_development_silver.py --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als_eval_only.yaml --max-events $maxEvents --output "$taskRoot/eda/attempt-01"
if ($LASTEXITCODE -ne 0) { throw 'EDA failed' }
```

Readiness returning 0 means inspection completed. Inspect the JSON's
`generation_scope`, `generation_users`, `scoring_pairs` and
`ready_for_current_als`; eval-only serving/pipeline flags are not fit gates.

## Decision after observed counts

No model fit is part of this data handoff. A planning target is not permission
to raise caps, shrink the candidate catalog or filter difficult users. If v4
exceeds budget or misses the target, retain the actual report and disclose
the tradeoff before a versioned, quality-independent sizing decision. Keep
all prior attempts. Aggregate development-holdout diagnostics have already
informed this expansion; results remain development evaluation.

Observed results and the delivery references will be added after execution.
