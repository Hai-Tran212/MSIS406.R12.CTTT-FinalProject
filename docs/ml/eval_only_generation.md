# Evaluation-only generation — M2 handoff, 18 November 2026

Use this direct comparison path when all-train recommendation generation blocks
a larger development cohort. **This changes workload, not the training objective,
evaluation population, catalog, algorithm parameters or dataset acceptance.**
M1/M3 review and the new cohort decision remain separate from code readiness.

## Contract

| Config | Generation users | Scoring guard | Serving orchestration |
|---|---|---|---|
| `configs/als.yaml` (historical/default) | All positive train users | `U_train * I <= 1,000,000` | Existing path supported |
| `configs/als_eval_only.yaml` | All frozen evaluation users | `U_eval * I <= 1,000,000` | Rejected; use direct comparison |

Both paths train on **all** positive train interactions (cap 100,000), preserve
all train user/item factors and validate the saved model against all train IDs.
Both ALS and weighted popularity generate for exactly the selected population.
There is no per-user sampling, candidate truncation or new scorer. Default block
sizes remain 128 users by 256 items; limits/parameters/seed are unchanged.

`generation_scope` is explicit in new comparison receipts. Its supported values
are `all_train_users` and `evaluation_users`. Configs/receipts without the field
retain historical all-train semantics; an eval-only receipt cannot omit it.

Receipt `counts.train_users` always describes the complete training population.
`counts.requested_users` and prediction table rows describe generation users;
`counts.scored_pairs = requested_users * candidate_items`. Each per-user metric
table still has exactly `evaluation_users` rows. Guards reject excessive work
from metadata before preparation bytes/model fitting; the scorer also checks
actual requested cardinality before scoring. Generation count/membership and
model factor read-back are checked independently.

MAP@10, Recall@10 and coverage@10 already use the **frozen evaluation users** in
`models.ranking.evaluate_ranking`. Coverage is distinct items recommended to
those users divided by the complete train catalog. Generating extra non-eval
lists does not expand that numerator. A fixed fitted model must therefore give
the same evaluation rankings/quality metrics in both modes. The diagnostic
`generated_users` and workload differ. Missing evaluation predictions retain
their zero contribution; they must not shrink the denominator.

The full serving pipeline and raw-ID export reject eval-only mode rather than
claiming that all train users were served. `models.run_ml` remains the historical
all-train/serving path; **do not use it for this reduced comparison**.

## Preflight for M1

Pull the M2 delivery commit into the integrated checkout, with the accepted
Silver/config/package at their original relative paths. Run from that checkout
root using the pinned Docker image. Do not edit existing manifests/checksums.

```powershell
$silver = '<new-Silver-stage-directory-relative-to-repo-root>'
$maxEvents = <agreed-positive-cohort-event-bound>
docker compose run --rm -T dev python scripts/check_ml_readiness.py --input "$silver/silver" --input-manifest "$silver/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als_eval_only.yaml --serving-config configs/serving.yaml --max-events $maxEvents --output artifacts/cohort-preflight-v4-attempt-01.json
if ($LASTEXITCODE -ne 0) { throw 'Preflight inspection failed' }
$ready = Get-Content -LiteralPath artifacts/cohort-preflight-v4-attempt-01.json -Raw | ConvertFrom-Json
if ($ready.generation_scope -ne 'evaluation_users' -or -not $ready.ready_for_current_als) { throw 'Comparison workload is not ready' }
```

Choose the explicit event bound and policy/budget **before** a source scan;
do not use the placeholder literally or silently accept unbounded input.
The default bound is 20,000; a larger cohort requires an explicit agreed bound.
The inspection prints PASS when inspection succeeds even if some gates fail:
always inspect the JSON before fitting. New fields include:

- `generation_scope`, `generation_users`, `scoring_pairs` for the selected mode.
- `all_train_scoring_pairs` for comparison with the historical workload.
- Complete train/evaluation/label/cold/excluded counts and config identities.
- `ready_for_current_als`: technical training/comparison gates only.
- `ready_for_current_local_pipeline`: false for eval-only, because serving is
  not supported. The all-train serving diagnostic is not a comparison gate.

M1/M2/M3 must separately agree cohort quality/coverage and runtime budget. A
positive population is a technical guard, not quality acceptance. The proposed
target near 100 eligible users is not encoded as a statistical minimum. Changing
generation scope alone does not create more eligible users.

## Preparation and comparison after cohort acceptance

Keep protocol UTC windows, weights 1/3/5/0, K=10, candidate/repeat/missing/cold
policies and sealed real final-test guard unchanged. Use fresh names on retry:

```powershell
$codeSha = (git rev-parse HEAD).Trim()
$runId = 'development-v4-comparison'
$attemptId = '01'
$output = 'artifacts/development-v4-comparison'
docker compose run --rm -T dev python -m models.prepare_training_data --input "$silver/silver" --input-manifest "$silver/manifest.json" --output $output --config configs/evaluation_protocol.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha
if ($LASTEXITCODE -ne 0) { throw 'Preparation failed' }
$prep = "$output/run_id=$runId/stage=ml_preparation/attempt_id=$attemptId"
docker compose run --rm -T dev python -m models.run_als --input $prep --input-manifest "$prep/manifest.json" --output $output --config configs/als_eval_only.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha
if ($LASTEXITCODE -ne 0) { throw 'Comparison failed' }
$comparison = "$output/run_id=$runId/stage=als_development/attempt_id=$attemptId"
docker compose run --rm -T dev python -c "import sys; from common.storage import read_json; from models.run_als import validate_als_manifest; validate_als_manifest(read_json(sys.argv[1])); print('PASS: comparison receipt')" "$comparison/manifest.json"
if ($LASTEXITCODE -ne 0) { throw 'Comparison receipt invalid' }
```

These are reproduction instructions, not evidence that v4 or an official H03
comparison has already been run. Models are fixed; do not tune on holdout.
`run_als.duration_seconds` covers both methods, validation and I/O, not ALS-only
fit time. Keep all exact source/config/input identities and per-user outputs.

## Review and delivery responsibilities

M2 provides this code/config/commands via Git, plus validation evidence. M1 can
prepare sampling policy and namespace in parallel, then uses the new preflight
on a versioned complete-history cohort. Raw CSVs should not be copied merely
to move code. Send missing data/output artifacts separately from the source.

M3's existing v3 comparison stays provisional. For ML read-back, M3 should
supply the original `als_development` manifest, `metrics.json`, four prediction/
per-user Parquet tables and logs; the review receipt alone is insufficient to
recompute MAP/Recall. Exact reviewer source must match its recorded hash.
The reviewer currently treats unequal missing counts as unequal scope; this
needs M3 review if missing predictions occur. Keep the common evaluation
denominator and report each method's missing count separately.

After new input acceptance, M2 returns H03 metrics/predictions/mappings/receipts
and M1/M2 provide H04 exact commands/runtime/inputs/tolerance for M3's independent
rerun. Passing fixture regressions or v3 readiness does not close F01/F03/F05.

Historical H02 v3 artifacts are immutable. The 17 November review ZIP predates
this implementation and does not contain the new mode. Use the delivery Git
commit/config instead of relabeling that ZIP or old receipts.

## Validation on 18 November

[Compact evidence](evidence/eval_only_validation_20261118.json) records exact
tested source/config hashes, input identity and timings:

- Focused regression: **38 passed** in 102.11 s.
- Full verification: quality, Spark smoke and **365 passed**, two existing
  PySpark deprecation warnings, tests in 580.18 s; whole command 597.71 s.
- Host-tooling regression: **25 assertions passed**.
- Source package builder includes the new eval-only config.
- Real bounded H02 v3 preflight: **PASS** in 54.59 s; train users/items remain
  410/2,380, generation users 11, selected-mode pairs 26,180 versus historical
  all-train pairs 975,800. No real-data model fit or final-test read occurred.

H02 preflight reused the existing receiver at `/workspace` with read-only mounts
of the new `src/`, `scripts/` and `configs/`; it did not overwrite old code/data
snapshots or manifests. Future users should pull the source delivery and run
from a checkout with the new cohort's original artifact layout. This validates
the mode on available input; it does not establish quality for 11 users or
guarantee resources for an unmeasured larger cohort.
