# H01 — M2 local comparison handoff, 16/11/2026

Owner: M2. Consumers: M1 (data/integration), M3 (evaluation/reproduction).
Status: prepared for consumer review; acceptance by M1/M3 remains separate.

Integration checks: quality and pinned Spark smoke PASS; full local suite
**336 passed, 2 existing PySpark deprecation warnings**, 619.72 seconds.
Log: `artifacts/m2-main-integration-20261116/attempt-01/full-verification-02.log`.
The first invocation found Docker stopped; the successful invocation ran
after starting the local Linux engine. Sender archive-rehearsal results are
recorded separately with the bundle, not inferred from these test counts.

## 1. Scope and source identity

H01 supplies executable source/configs and the commands below before a real
model or final cohort is available. The reduced path is:

```text
accepted M1 Silver -> models.prepare_training_data -> models.run_als
                   -> ALS + weighted popularity -> metrics/predictions/model
```

`run_als` runs both methods. This path does not call `models.run_ml`, whose
historical outer receipt still requires a serving-export child. Existing
runner/export code is preserved; analytics/serving/cloud are not prerequisites.

Source is the integration of M2 checkpoint `2a82217` and main `e88c767`.
The **full executable commit** and source-archive/config SHA-256 values are
recorded in the accompanying `handoff.json`. Use that file rather than the
historical SHAs in older readiness reports. A local branch name alone does
not deliver the source to another machine.

Local bundle location, outside Git:
`artifacts/handoffs/m2-h01-local-20261116/attempt-01/`.
The bundle contains `project-source.zip`, `handoff.json` and sender verification
evidence. No real raw dataset, trained model, credentials or `new 3mems/` plan is required
inside the source archive. Transfer/consumer acceptance is not implied by
creating the bundle locally.

## 2. Runtime and config graph

Use the existing Docker image/runtime: Python **3.11.14**, Java **11.0.29**,
PySpark **3.5.3**, `bigdata-project-runtime:0.1.0`. Actual image identity is
recorded with the bundle. Compose sets `local[2]`, Spark driver memory `1g`
and four shuffle partitions. Driver memory is not a total container/RSS cap.
Dynamic allocation must remain disabled for blockwise local checkpoints.

| Entry | Dependencies and purpose |
|---|---|
| [evaluation_protocol.yaml](../../configs/evaluation_protocol.yaml) | [project.yaml](../../configs/project.yaml), [data_contract.yaml](../../configs/data_contract.yaml); preparation/evaluation semantics |
| [als.yaml](../../configs/als.yaml) | Protocol + [popularity.yaml](../../configs/popularity.yaml); fixed fit/scoring limits |
| [serving.yaml](../../configs/serving.yaml) | Readiness diagnostic only; its 20-user cap does not gate reduced comparison |
| [toolchain lock](../../configs/toolchain.lock.json) | [Dockerfile](../../docker/Dockerfile), [requirements](../../requirements.txt) and [dependency lock](../../requirements/common.txt) |

No change of protocol status to `accepted` is made on behalf of the consumers.

## 3. Frozen development semantics

| Property | Current executable definition |
|---|---|
| Train | `[2019-10-01, 2019-11-01)` UTC |
| Holdout | `[2019-11-01, 2019-11-15)` UTC |
| Evidence | Development chronological holdout evaluation |
| Objective | Future purchases for known users; repeat purchases allowed |
| Weights | view/cart/purchase/remove = 1/3/5/0 |
| Interactions | Sum positive train weights per user/item; zero-weight events create no train eligibility or ID mapping |
| Candidates | All positive-train items; mappings derived from train only |
| Labels | Distinct holdout purchase items in candidate catalog |
| Evaluation users | Train-known users with at least one eligible label, frozen before predictions |
| Missing/cold | Missing lists contribute zero; cold entities and label exclusions reported separately |
| K/order | K=10; effective K=min(10, candidates); score descending, raw product ID ascending |
| Metrics | MAP@10, Recall@10, catalog coverage@10; no new NDCG implementation |
| Popularity | Sum train preference, same candidates/K/population/repeat policy as ALS |
| ALS | rank=8, maxIter=10, regParam=0.1, alpha=40, seed=42, user/item blocks=2/2; implicit preferences |

Real data from 15/11 onward is outside this path. Keep sealed final-test
policy/checksums unchanged. Debugging decisions influenced by development
holdout must be disclosed; rerunning frozen code does not create independent
final-test evidence. ALS need not beat popularity.

## 4. Workload/readiness gates

- Train interactions: at most **100,000**.
- Current caller generates for **all train users**; scoring work is
  `train_users * train_items`, at most **1,000,000** pairs.
- Block sizes 128 users × 256 items bound each score table to at most 32,768
  pairs. They do not remove the total-work guard or prove lower total RSS.
- Evaluation users, generation users and serving users are separate counts.
  The reduced path has no serving-user requirement.
- The inspection CLI returns 0 when inspection completes, even if blockers
  exist. Read `ready_for_current_als` and the individual checks. The historical
  `ready_for_current_local_pipeline` also checks serving and is not this
  reduced path's acceptance flag.
- Readiness does not fit a model. A positive population permits a smoke run;
  quality-cohort suitability also needs coverage/counts agreed with M1/M3.

If all-train scoring blocks the agreed cohort, comparison-only scoring is a
separate M2 change to caller/config/guards/receipt validation and tests. It
is not implemented by these commands. Preserve all frozen evaluation users
and candidates; do not increase caps or filter failed users to pass.

## 5. Reproduce the commands on the supplied synthetic fixture

Run from the source root containing `compose.yaml`. With a bundle:

```powershell
Expand-Archive -LiteralPath project-source.zip -DestinationPath source
Set-Location source
$handoff = Get-Content -LiteralPath ../handoff.json -Raw | ConvertFrom-Json
$codeSha = $handoff.code_sha
```

For a Git checkout, use the exact source commit supplied in H01. Do not
substitute the SHA of another checkout or an older owner snapshot.

Start Docker Linux containers. Build the pinned image using team setup if
it is absent; the sender rehearsal uses the existing image. Every native
command below must exit 0 before proceeding. A retry uses a new attempt ID.

```powershell
$runId = 'h01-fixture'
$attemptId = '01'
$outputRoot = 'artifacts/h01-rehearsal'
$silverStage = "$outputRoot/run_id=$runId/stage=bronze_to_silver/attempt_id=$attemptId"
$prepStage = "$outputRoot/run_id=$runId/stage=ml_preparation/attempt_id=$attemptId"
$comparisonStage = "$outputRoot/run_id=$runId/stage=als_development/attempt_id=$attemptId"

docker compose run --rm -T dev python -m processing.bronze_to_silver --input tests/fixtures/pipeline_ml_fixture.csv --input-manifest tests/fixtures/pipeline_ml_input_manifest.json --output $outputRoot --config configs/data_contract.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha

docker compose run --rm -T dev python -m common.manifest --manifest "$silverStage/manifest.json"

docker compose run --rm -T dev python scripts/check_ml_readiness.py --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als.yaml --serving-config configs/serving.yaml --max-events 20 --output "$outputRoot/readiness-$runId-$attemptId.json"

docker compose run --rm -T dev python -m models.prepare_training_data --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --output $outputRoot --config configs/evaluation_protocol.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha

docker compose run --rm -T dev python -m models.run_als --input $prepStage --input-manifest "$prepStage/manifest.json" --output $outputRoot --config configs/als.yaml --run-id $runId --attempt-id $attemptId --code-sha $codeSha
```

Validate child receipts/read recorded metrics without fitting again:

```powershell
docker compose run --rm -T dev python -c "import sys; from common.storage import read_json; from models.prepare_training_data import validate_preparation_manifest; validate_preparation_manifest(read_json(sys.argv[1])); print('PASS: preparation receipt')" "$prepStage/manifest.json"

docker compose run --rm -T dev python -c "import sys; from common.storage import read_json; from models.run_als import validate_als_manifest; validate_als_manifest(read_json(sys.argv[1])); print('PASS: comparison receipt')" "$comparisonStage/manifest.json"

docker compose run --rm -T dev python -c "import json,sys; from common.storage import read_json; print(json.dumps(read_json(sys.argv[1]), indent=2))" "$comparisonStage/metrics.json"
```

Expected fixture counts: raw/Silver=20/20, duplicate/quarantine=0/0,
train/holdout=10/10, train users/items/interactions=3/3/6, evaluation users=2,
generation users=3, scoring pairs=9, requested/effective K=10/3. Both methods
have zero missing users. Metrics are in [0,1]; do not require identical model
file bytes or floating-point factors after independent refitting.

The CLI itself checks Parquet/model read-back before publishing completed
manifests. M3 can read the four comparison Parquet tables and join predictions
to preparation mappings for raw-ID examples; no full serving export is needed.

## 6. H02 real input and H03 output contract

M1 supplies an accessible completed `bronze_to_silver` manifest and its exact
`output_uri + '/silver'` directory, supporting configs and all referenced
bytes. Keep the mount/URI layout used by the immutable receipt; do not edit
checksums to relocate it. M2 validates schema/version, selected development
files, eligibility and workload before fitting.

For real Silver, start at readiness above, replacing the Silver paths and
using a bounded `--max-events` agreed for that input. Do not run the fixture
ETL command against a multi-GB source. A real run needs its own output/run/
attempt namespace and source identity. H01 does not authorize a full-source
scan or a scale run.

The M1 cohort reported on 16/11 (454 events, 1 evaluation user) is a smoke
input; actual artifacts still need transfer or recreation. It is not the
official quality comparison. The old prefix handoff has zero eligible users.

| Output | Where/meaning |
|---|---|
| Preparation | Five tables: train_interactions, user_mapping, item_mapping, development_labels, evaluation_users; `ml_preparation/manifest.json` |
| Comparison | `als_development/manifest.json`, `metrics.json`, `model/` and four Parquet output tables |
| Predictions | `user_idx int`, ordered array of `{item_idx int, score double}`; raw IDs via mappings |
| Per-user metrics | user_idx, recommendation_count, relevant_count, hits, ap_at_k, recall_at_k |
| Counts | Train/evaluation/requested-generation counts and cold/excluded/missing diagnostics; preserve denominators |
| Timing | `run_als.duration_seconds` is combined comparison-stage time, including both methods, validation and I/O; not a separate ALS fit benchmark |
| Identity | Code/config/upstream/model/output references in the receipts; publish only after validation/read-back |

Reuse the owner validators above; M1's generic manifest CLI is for the Silver
receipt, not a substitute validator for ML-specific child receipts. Keep
parents/configs available for provenance checks. Do not send just a metric
screenshot or a private producer-machine path.

## 7. Acceptance and next action

H01 is ready for review when the source/config package is accessible and the
commands pass the sender's fixture rehearsal. M1/M3 acceptance and the real
H02/H03 comparison remain separate. Protocol statuses remain pending review.

M1 can prepare/version the larger cohort using the integrated sampler while
M2 supplies H01. M3 can review metric/population semantics and prepare report
tables now. After accepted real input: readiness -> comparison -> H03/H04 ->
independent rerun by M3. No analytics/serving/cloud handoff is inserted here.
