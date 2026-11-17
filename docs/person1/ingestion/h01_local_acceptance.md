# New-plan M1-01 — H01 local technical verification

Owner: M1, AI-assisted execution and documentation. Producer: M2.
Consumers/reviewers: M2 for source/input compatibility; M3 for protocol semantics
and evidence readability. This is phase 1 of the reduced local plan, not the
historical Phase 1 data-contract task.

## Scope and source identity

This work implements **M1-01/H01**, principally T07 and the T01 inventory.
It receives and checks the existing sampler/runtime/ML implementation and runs
the supplied synthetic fixture through the direct CLIs. It does not select a
new real cohort, close H02/F01/F03/F05, or implement the optional T09 wrapper.

| Identity | Value |
|---|---|
| M1 source | Main `e88c767bd3a14990c6d91b0e22b513592e442320`, including cohort commit `af3f1aa809deca8e737f28150d04d9cce985fda7` |
| M2 source / integration base | `22a17ff81c27b2e9835fb1224aea52a7058fcdd0`, containing M1 main and M2 `2a82217066dba31847a53fd8ba7943685f259e2f` |
| M1 task branch | `m1/h01-local-acceptance`, created from that integration base |
| Received bundle | `artifacts/handoffs/m2-h01-local-20261116/attempt-01/` |
| Source archive | `project-source.zip`, 459,803 bytes, SHA-256 `c5f9c2e3a5f3c527f7c18834c6c4781537231491b71becbb4bd6cac4b81e8318` |
| Execution root | The bundle's extracted `source/`, mounted alone at `/workspace` |
| Evidence | [M1 H01 verification JSON](../evidence/h01-m1-local-acceptance.json) |

All 193 extracted source files matched the archive. All 12 config/runtime
references matched `handoff.json`. The Git checkout's `toolchain.lock.json`
differs from the archive only by LF/CRLF (509 versus 524 bytes); the replay
used the unchanged archive bytes. No checksum was rewritten to accept drift.
Existing local edits to `phase4_fix_priorities.md` were preserved and were
outside the mounted execution source.

## Protocol and config review

| Item | Reviewed executable definition |
|---|---|
| Config graph | `evaluation_protocol.yaml` -> `project.yaml` + `data_contract.yaml`; `als.yaml` -> protocol + `popularity.yaml` |
| Data window | Train `[2019-10-01, 2019-11-01)`, holdout `[2019-11-01, 2019-11-15)`, UTC |
| T01 sampler inventory | Reuse `ingestion.build_samples --mode cohort`; user hash/buckets and whole history in the declared window; the existing `modulo=100000`, bucket `[0]` is a smoke policy, not a newly accepted quality cohort |
| Preferences and mappings | Positive train weights only: view/cart/purchase/remove = 1/3/5/0; sorted train raw IDs mapped to int32 |
| Candidates and users | Positive-train item catalog; train-known users with at least one eligible distinct holdout purchase item; freeze before predictions |
| Fairness | Repeat purchases allowed; identical labels/candidates/K/population for both methods; missing lists contribute zero; cold/excluded counts retained |
| Ranking and metrics | K=10, effective K=min(10, catalog size), score descending/raw product ID ascending; MAP, Recall and catalog coverage retained |
| Fixed ALS | rank=8, maxIter=10, regParam=0.1, alpha=40, seed=42, user/item blocks=2/2, implicit preferences |
| Workload | At most 100,000 interactions and 1,000,000 `train_users * train_items` pairs; all train users are generated |
| Block scoring | Existing exact scorer, blocks 128 users x 256 items; total-work cap remains; dynamic allocation must be disabled |
| Serving diagnostic | `serving.yaml` is required by readiness; its 20-user cap does not gate the reduced ALS comparison |

Runtime and observed outputs are recorded in the JSON evidence. Driver memory
`1g` is a Spark setting, not a total container/RSS limit. Comparison duration
is the complete ALS/popularity stage, including validation and I/O.

## Observed result — 17 November 2026

**M1-01 local technical work is complete.** The direct CLI chain, Silver
validator, both ML owner validators and fresh nine-table Parquet read-back
passed on the M1 machine, using the received archive unchanged.

| Check | Observed result |
|---|---|
| Reconciliation | 20 raw = 20 Silver + 0 duplicates + 0 quarantine |
| Split and train workload | 10 train / 10 holdout events; 3 users, 3 items, 6 positive interactions |
| Evaluation / generation | 2 evaluation users / 3 generation users; zero missing users for both methods |
| Readiness / scoring | `ready_for_current_als=true`; 9 scoring pairs; requested/effective K=10/3 |
| Fresh read-back | Five preparation and four comparison tables matched receipt counts and schemas |
| Runtime | Python 3.11.14, Java 11.0.29, Spark 3.5.3, `local[2]`, UTC, four shuffle partitions; read-back dynamic allocation=false |
| Observed stage durations | Silver 45.80 s; preparation 69.70 s; complete comparison 88.27 s |

Synthetic-only metrics matched the sender fixture within `1e-12`:

| Method | map_at_k | recall_at_k | catalog_coverage_at_k |
|---|---:|---:|---:|
| ALS | 0.5 | 1.0 | 1.0 |
| Weighted popularity | 0.6666666666666666 | 1.0 | 1.0 |

These numbers verify the fixture path, not predictive quality. The earlier
check on the same unchanged business source passed repository/quality/Spark
smoke and **216 ML-scope tests**, with two PySpark deprecation warnings;
that suite was not repeated for these documentation/evidence additions.

## Commands and immutable outputs

The recorded run uses `run_id=m1-h01-fixture-20261117`, attempt **02**. Host
logs and preflight inventory are under
`artifacts/m1-h01-acceptance-20261117/attempt-02/` at the checkout root.
The initial attempt stopped in host PowerShell while handling Docker progress
on stderr, before the Silver command; its log is retained as attempt 01.

The commands below reproduce the recorded invocation. **Choose an unused
attempt/output before running them again.** Stop after any nonzero native
exit code. Readiness may exit 0 with blockers: explicitly require
`ready_for_current_als=true` before fitting.

From the checkout root:

```powershell
Set-Location artifacts/handoffs/m2-h01-local-20261116/attempt-01/source
$handoff = Get-Content -LiteralPath ../handoff.json -Raw | ConvertFrom-Json
$codeSha = $handoff.code_sha
$project = 'm1-h01-acceptance-20261117'
$outputRoot = 'artifacts/m1-h01-rehearsal-20261117'
$runId = 'm1-h01-fixture-20261117'
$attemptId = '02' # Recorded attempt; select an unused value for a new run.
$silverStage = "$outputRoot/run_id=$runId/stage=bronze_to_silver/attempt_id=$attemptId"
$prepStage = "$outputRoot/run_id=$runId/stage=ml_preparation/attempt_id=$attemptId"
$comparisonStage = "$outputRoot/run_id=$runId/stage=als_development/attempt_id=$attemptId"
$readinessPath = "$outputRoot/readiness-$runId-$attemptId.json"

docker compose -p $project run --rm -T dev python -m processing.bronze_to_silver --input tests/fixtures/pipeline_ml_fixture.csv --input-manifest tests/fixtures/pipeline_ml_input_manifest.json --output $outputRoot --config configs/data_contract.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha
docker compose -p $project run --rm -T dev python -m common.manifest --manifest "$silverStage/manifest.json"
docker compose -p $project run --rm -T dev python scripts/check_ml_readiness.py --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als.yaml --serving-config configs/serving.yaml --max-events 20 --output $readinessPath

$readiness = Get-Content -LiteralPath $readinessPath -Raw | ConvertFrom-Json
if ($readiness.ready_for_current_als -ne $true) { throw 'Readiness did not pass ALS gates' }

docker compose -p $project run --rm -T dev python -m models.prepare_training_data --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --output $outputRoot --config configs/evaluation_protocol.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha
docker compose -p $project run --rm -T dev python -m models.run_als --input $prepStage --input-manifest "$prepStage/manifest.json" --output $outputRoot --config configs/als.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha
```

Owner receipt validation and metric read-back do not fit again:

```powershell
docker compose -p $project run --rm -T dev python -c "import sys; from common.storage import read_json; from models.prepare_training_data import validate_preparation_manifest; validate_preparation_manifest(read_json(sys.argv[1])); print('PASS: preparation receipt')" "$prepStage/manifest.json"
docker compose -p $project run --rm -T dev python -c "import sys; from common.storage import read_json; from models.run_als import validate_als_manifest; validate_als_manifest(read_json(sys.argv[1])); print('PASS: comparison receipt')" "$comparisonStage/manifest.json"
docker compose -p $project run --rm -T dev python -c "import json,sys; from common.storage import read_json; print(json.dumps(read_json(sys.argv[1]), indent=2))" "$comparisonStage/metrics.json"
```

The stage CLIs perform Spark read-back before publishing completed manifests.
The consumer read-back in the evidence also reopens all five preparation and
four comparison tables and checks their declared row counts and schemas.
Use the owner's ML validators for ML receipts; `common.manifest` validates the
Silver receipt and is not a substitute for those validators.

## Acceptance boundary and next handoff

The evidence records M1-side technical execution. M2 acknowledgement, M3
semantic review and independent human review remain separate; protocol/config
statuses are not changed on their behalf. Fixture metrics are not real-data
quality results and this replay is not the independent M3 rerun for F05.

### User-adopted M2 baseline for H02 — 17 November 2026

The user instructed M1 to adopt M2's supplied proposal ("chốt theo m2").
For **M1-02/M1-03 and H02**, use the following baseline from
[M2 H01](../../ml/h01_local_handoff.md), the current ML configs and
M2's historical scope review (`docs/new_scope_plan_review_20261116.md`,
retained in Git history):

| Dimension | Adopted planning decision |
|---|---|
| Work limits | At most 100,000 positive train interactions and 1,000,000 `train_users * train_items` scoring pairs; keep current caps |
| Runtime | Existing pinned image; `local[2]`, configured Spark driver memory `1g`, four shuffle partitions, dynamic allocation disabled; no new total-RAM or wall-time cap was specified by M2 |
| Evaluation-count target | Aim for tens to hundreds of eligible evaluation users, as discussed in M2's review; this is a planning goal, not a fixed statistical threshold. M2 supplied no exact minimum quality count |
| Coverage | Preserve selected-user history throughout the declared train/holdout window; report actual date, event-type, category and activity coverage, train users/items/interactions and eligible/cold/excluded counts. No new category/event quotas are imposed |
| Protocol | Keep UTC windows, weights 1/3/5/0, K=10, existing candidates/labels/repeat policy and MAP/Recall/coverage; no selection by future labels or model quality |
| Pre-fit gate | Require `ready_for_current_als=true` on the exact Silver manifest and review actual coverage/counts. Positive evaluation population alone remains a smoke guard |
| Over-budget input | M2 handles a comparison-only caller/config change if needed, or M1 versions the cohort policy before freeze; preserve frozen evaluation users and candidates, and do not simply raise caps |

This records the user's adoption of the M2 baseline for M1 planning. It does
not assert a new message/acknowledgement from M2, M3 review or real-cohort
acceptance. Record observed runtimes and the recipient's actual resource
settings during preflight; the historical 1-user smoke is not the quality run.

Reuse the sampler and Silver pipeline with versioned selection and new
attempts under this baseline. Supply actual accessible
Silver/quarantine, selection/Silver manifests, config/source identities,
coverage/counts and receiver-specific mounts/working directory. M1 raw files
remain at `data/raw/2019-Oct.csv` and `data/raw/2019-Nov.csv`; only metadata was
inspected here. M2's raw paths may differ and do not require moving raw files.

The historical 454-event, 46-user cohort with one evaluation user remains a
technical smoke. The ETL-only handoff helper's missing `development_cohort`
support belongs to the subsequent H02 packaging task; no helper, sampler,
scorer, runner, dependency or runtime was rewritten in this phase.
