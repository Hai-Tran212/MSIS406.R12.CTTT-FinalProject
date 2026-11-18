# H02 expanded cohort — execution results, 18 November 2026

Owner: M1. Policy and budgets were recorded before extraction in
[the v4 declaration](h02_v4_cohort_handoff.md). This record will contain
observed data/readiness and delivery references; model comparison belongs
to M2 and is not claimed by a data handoff.

## Selected candidate — v5

V4 reached 134 evaluation users but exceeded the unchanged scoring cap.
V5 is a fixed resource-only hash retention of the completed v4 raw cohort,
using the existing sampler with residues 0–59 modulo 101. Every retained
user keeps complete history. No original source was rescanned for v5.

| Observed quantity | V3 history | V4 expansion | Selected v5 |
|---|---:|---:|---:|
| Raw selected events | 8,419 | 101,975 | 60,983 |
| Selected users | 567 | 6,236 | 3,693 |
| Silver events | 8,412 | 101,889 | 60,925 |
| Duplicates / quarantine | 7 / 0 | 86 / 0 | 58 / 0 |
| Train users | 410 | 4,532 | 2,697 |
| Candidate items | 2,380 | 16,058 | 11,188 |
| Train interactions | 3,017 | 35,305 | 21,331 |
| Evaluation users / eligible purchase pairs | 11 / 15 | 134 / 186 | 78 / 100 |
| Eval-only scoring pairs | 26,180 | 2,151,772 | 872,664 |
| Within 1M eval-only cap | Yes | No | Yes |

The v3 eval-only number is the M2 mode's preflight workload on historical
input, not a new model fit. V5 `generation_scope=evaluation_users` and
`ready_for_current_als=true`. Historical all-train generation would require
30,174,036 pairs for v5, so M2 must select the explicit eval-only config.

**The planning target of about 100 evaluation users was not fully reached.**
V5 improves the population from 11 to 78 while respecting the fixed budget.
Keep this tradeoff visible; technical readiness is not statistical adequacy
or M2/M3 quality acceptance. Do not chase the target by filtering individual
labels, cutting candidates or changing the cap. No model metrics were used
for sizing; aggregate development-holdout diagnostics informed this decision
and must be disclosed as development evaluation.

## Coverage and quality

V5 covers all 45 UTC dates in the development window, with 534 category IDs,
119 category-code groups and 15,582 distinct products. Accepted events are
58,498 views, 1,446 carts and 981 purchases. Train/holdout counts are
38,140/22,785. Reconciliation is `60,983 = 60,925 + 58 + 0`.

There are 21,184 `unknown` category-code events; normalized null checks do
not imply the raw source had no missing values. Median activity is five
events/user; the 37 most active users contribute about 15.77% of events.
Ninety-three zero-price events are retained under the existing contract.

Holdout contains 267 purchase events, 212 distinct purchase pairs and
159 raw label users. Cold diagnostics report 65 users and 40 items.
Cold-user/cold-item pairs overlap: `212 - (83 + 41 - 12) = 100` eligible
pairs. Excluded label users are 81, leaving 78 evaluation users.
The exact activity histogram, daily/category tables and price summaries
are in `artifacts/cohort-h02-v5-20261118/eda/attempt-01/`.

## History and source identity

V4 independently scanned the two original supplied CSVs in 1,111.54 seconds
(about 18.5 minutes). It retained all 589 v2 users and their 8,695 raw-field
records unchanged. V5 retention took 14.73 seconds on the bounded v4 CSVs;
all retained-user raw-field multisets match the parent exactly.

Source size/mtime remained unchanged; no full-source hash or whole-source
quality claim is made. V1/v2/v3 and the diagnostic v4 remain intact. V5's
effective selection is v4's raw-source policy AND the declared v5 retention.
Its lineage is supplied, not presented as a fresh original-source extraction.

## Consumer paths

| Item | Repository-relative path |
|---|---|
| V5 selection | `data/samples/run_id=dev-cohort-h02-v5-20261118/stage=development_cohort/attempt_id=01/manifest.json` |
| V5 Silver manifest | `artifacts/cohort-h02-v5-20261118/runs/run_id=cohort-h02-v5-20261118/stage=bronze_to_silver/attempt_id=01/manifest.json` |
| Readiness | `artifacts/cohort-h02-v5-20261118/readiness.json` |
| EDA | `artifacts/cohort-h02-v5-20261118/eda/attempt-01/profile.json` |
| Primary data bundle | `artifacts/handoffs/m1-h02-expanded-20261118/attempt-01/` |
| Parent v4 bundle | `artifacts/handoffs/m1-h02-expanded-20261118/parent-v4/` |

Run from the repository root containing `compose.yaml`. The Silver input is
the selected manifest's `output_uri + '/silver'`. M2 uses
`configs/als_eval_only.yaml`, an explicit event bound of 200,000 and fresh
preparation/comparison namespaces. Source base is
`6c77ea1b70cf3d20fc4fd5e99369a4330820bc57`; exact source/config bytes travel
with the data rather than reusing the old H01 ZIP's source identity.

Direct ML commands are in [M2 eval-only delivery](../../ml/eval_only_generation.md).
The receiver README in the final bundle binds the exact candidate paths.
M3 can use these coverage/cold/excluded diagnostics; H03 metrics and the F05
independent comparison rerun remain separate from this data handoff.

## Verification and delivery

Producer CSV history, Silver reconciliation/manifest, readiness and EDA have
passed. A clean receiver source/data extraction also preserves all retained
histories with original multi-GB CSVs absent. Receiver readiness counts,
checks, scope and workload match the producer exactly: 78 generation users,
872,664 pairs and technical readiness true.

`scripts/verify.ps1 -Scope all` passed quality, Spark smoke and **365 tests**,
with two existing PySpark deprecation warnings, in 644.37 pytest seconds.
No `src/`, script, old runtime/config or historical output was changed.
The M1 waiting branch and its pre-existing priorities stash remain intact.

Exact references, profiles, validation and runtime observations are in
[the versioned evidence record](../evidence/h02-expanded-cohort-20261118.json).
The source snapshot, primary v5 data, parent-v4 lineage, standalone README,
EDA exports and evidence were assembled at:

`artifacts/handoffs/m1-h02-expanded-20261118/attempt-01/h02-expanded-m1-to-m2-20261118.zip`

The outer ZIP and adjacent `.sha256` were then moved outside the repository
to `D:\tranh\Documents\Study\BigData\` at the user's request. The archive
is 16,779,445 bytes with SHA-256
`18a745ba9a30476d1920299a5f5635855dd18fc3c282cf1c577d6a64ec431b64`.
The user confirmed sending it to M2; payload bytes/receipts were not changed.
The receiver README supplies complete direct CLI arguments and namespaces. M2
still owns the new comparison; the package contains no model results and
does not claim H03/F05 or consumer quality acceptance.

Current follow-up docs are grouped in [M1 preparation](../preparation/README.md):
v5 inventory, English data appendix and H04 bindings/expected counts.
Comparison identities, metrics and tolerance remain pending M2 H03.

## Recorded v5 producer commands

These identify the completed attempt. Use new run/attempt names on retries;
do not overwrite the delivered parent/primary outputs. The v4 source scan,
package and Silver commands remain in the immutable v4 declaration.

```powershell
$parentManifest = 'data/samples/run_id=dev-cohort-h02-v4-20261118/stage=development_cohort/attempt_id=01/manifest.json'
$parent = Get-Content -Encoding UTF8 -LiteralPath $parentManifest -Raw | ConvertFrom-Json
$parentCsvs = @($parent.output_checksums | ForEach-Object { $_.uri })
$taskRoot = 'artifacts/cohort-h02-v5-20261118'
$project = 'm1-h02-v4-20261118'
$codeSha = '6c77ea1b70cf3d20fc4fd5e99369a4330820bc57'
docker compose -p $project run --rm -T dev python -m ingestion.build_samples --mode cohort --input @parentCsvs --output data/samples --config configs/cohort_h02_v5.yaml --run-id dev-cohort-h02-v5-20261118 --attempt-id 01
if ($LASTEXITCODE -ne 0) { throw 'V5 retention failed' }
$selectionPath = 'data/samples/run_id=dev-cohort-h02-v5-20261118/stage=development_cohort/attempt_id=01/manifest.json'
$selection = Get-Content -Encoding UTF8 -LiteralPath $selectionPath -Raw | ConvertFrom-Json
if ($selection.counts.sample_events -gt 200000) { throw 'Event budget exceeded' }
$csvInputs = @($selection.output_checksums | ForEach-Object { $_.uri })
docker compose -p $project run --rm -T dev python -m processing.bronze_to_silver --input @csvInputs --input-manifest $selectionPath --output "$taskRoot/runs" --config configs/data_contract.yaml --run-id cohort-h02-v5-20261118 --attempt-id 01 --code-sha $codeSha --python-package artifacts/cohort-h02-v4-20261118/package/project.zip
if ($LASTEXITCODE -ne 0) { throw 'V5 Silver failed' }
$silverStage = "$taskRoot/runs/run_id=cohort-h02-v5-20261118/stage=bronze_to_silver/attempt_id=01"
docker compose -p $project run --rm -T dev python scripts/check_ml_readiness.py --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als_eval_only.yaml --serving-config configs/serving.yaml --max-events 200000 --output "$taskRoot/readiness.json"
if ($LASTEXITCODE -ne 0) { throw 'V5 readiness inspection failed' }
docker compose -p $project run --rm -T dev python scripts/profile_development_silver.py --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als_eval_only.yaml --max-events 200000 --output "$taskRoot/eda/attempt-01"
if ($LASTEXITCODE -ne 0) { throw 'V5 EDA failed' }
docker compose -p $project run --rm -T dev python scripts/build_silver_handoff.py --manifest "$silverStage/manifest.json" --output artifacts/handoffs/m1-h02-expanded-20261118/attempt-01
if ($LASTEXITCODE -ne 0) { throw 'V5 data bundle failed' }
```
