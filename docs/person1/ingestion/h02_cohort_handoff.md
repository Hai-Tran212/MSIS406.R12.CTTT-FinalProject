# H02 — M1 development cohort and Silver handoff

Owner: M1. Consumers: M2 for readiness/ML and M3 for coverage/evidence review.
Tasks: M1-02/M1-03; techniques T01, T02 and T07. The baseline is DATA-003 and
the policy was declared in DATA-004 before inspecting this cohort's labels,
eligibility or model results. Consumer acknowledgement remains separate from
the producer's technical checks.

## Selected handoff candidate — v3

V3 satisfies the current M2 reduced-comparison readiness gates and retains
11 eligible evaluation users. M1's data/readiness work is technically verified;
M2 acknowledgement and M3 coverage/quality review remain separate. No real
model fit or comparison metrics are claimed by H02.

| Quantity | Observed v3 result |
|---|---:|
| Selected raw events / users | 8,419 / 567 |
| Silver / duplicates / quarantine | 8,412 / 7 / 0 |
| Train / holdout Silver events | 5,388 / 3,024 |
| Train users / items / interactions | 410 / 2,380 / 3,017 |
| Raw label users / excluded label users | 25 / 14 |
| Eligible evaluation users / purchase pairs | 11 / 15 |
| Current all-train scoring pairs | 975,800 <= 1,000,000 |
| Train interaction limit | 3,017 <= 100,000 |
| `ready_for_current_als` | true |

Final Silver profile: 45 active dates; 312 category IDs; 94 category-code
values, including normalized missing categories; 7,957 view, 241 cart and
214 purchase events. The profile contains the exact user-activity histogram.

The isolated receiver replay used M2's unchanged source archive plus the
delivered parent/primary data, with original raw CSVs absent. Its entire
readiness counts/checks and 975,800 scoring pairs matched the producer. It
also verified the complete raw-field histories of all 567 retained users
against the parent CSVs. This is a local transfer rehearsal, not M3's F05 run.

Ready-to-transfer package:
`artifacts/handoffs/m1-h02-cohort-20261117/attempt-03/h02-m1-to-m2-20261117.zip`
(2,904,963 bytes). SHA-256:
`17c24b2632cf5383929077e37f4721e1b1a997effea6d8190a841ea3bac6f552`.
The adjacent `.sha256` file records the same identity. The outer ZIP contains
source/data/lineage archives, checksum metadata, standalone receiver and M2
comparison commands, coverage/readiness records and producer evidence.

Verification: the backward-compatible handoff helper passed 12 focused
regressions on both ETL and cohort selections; full quality/runtime/test
verification passed **344 tests**, with two existing PySpark deprecation
warnings. Core `src/`, original configs and runtime remain at base `22a17ff`.

The 20-user serving diagnostic is false and does not gate this reduced path.
Eleven users reach the planning goal's lower range, not a statistically
validated minimum or a claim of population representativeness. M2 must keep
the complete frozen population and report cold/excluded/missing counts.

The primary data archive is under
`artifacts/handoffs/m1-h02-cohort-20261117/attempt-03/`. Its parent-v2 archive
is supplied for lineage; primary ML consumption starts from v3 accepted
Silver, not original raw CSVs. See [versioned producer evidence](../evidence/h02-cohort-validation.json)
for exact identities, profiles, validation and receiver-replay results.

## Fixed policy and scope

Use the existing sampler and Silver pipeline with
`configs/cohort_h02_v1.yaml`: `pmod(xxhash64(canonical_BIGINT_user_as_string),
10000) = 0`, retaining all selected-user events in
`[2019-10-01, 2019-11-15)` UTC from the two supplied raw CSVs.
This is ten times the historical smoke rate, chosen for workload planning;
the ratio itself does not establish coverage, quality or representativeness.
No prefix/row quota, label-based user selection or candidate truncation is used.

V1 completed with 5,833 selected events / 373 users and 5,830 accepted Silver
events (three duplicates, zero quarantine). Readiness passed the current ALS
caps: 2,190 interactions and 486,956 pairs. However, only **four evaluation
users** were eligible, below the agreed planning goal of tens to hundreds.
It is retained as a technical candidate, not declared the official quality
cohort. Silver covers 45 days, 273 category IDs and 85 category codes.

DATA-005 therefore declares **v2** before inspecting v2 readiness:
`configs/cohort_h02_v2.yaml`, modulo 20000 with buckets `[0,5000,10000]`.
Buckets 0/10000 contain all of v1; bucket 5000 adds a fixed independent hash
stratum, increasing the rate 1.5x. All histories and the current caps are kept.
No model was fitted to decide this change. Aggregate development-holdout
readiness influenced cohort sizing and must be disclosed; subsequent results
remain development evaluation, not an untouched final test.

V2 completed with 8,695 raw events / 589 users and 8,688 Silver events
(seven duplicates, zero quarantine). It reached **11 evaluation users**, but
the unchanged all-train caller would score **427 x 2,448 = 1,045,296 pairs**,
above the 1,000,000 cap. It is retained as a diagnostic/lineage candidate and
must not be fitted with the current caller as if readiness passed.

DATA-006 declares a resource-only **v3** before v3 readiness: use the existing
cohort sampler on the immutable v2 cohort CSVs and retain residues 0–95 modulo
101 (`configs/cohort_h02_v3.yaml`). This fixed predicate is independent of
labels/model scores. It keeps every event of each retained user, rather than
truncating histories, candidates or evaluation lists. The actual derived
selection has 8,419 raw events / 567 users; its complete retained-user raw-field
multisets match parent v2. No original raw files were rescanned in v3.

The effective v3 policy is the v2 raw-source hash selection followed by this
declared retention. Full-history scope is inherited from the completed v2
source extraction; v3 replay is not an independent original-source extraction.
The parent v2 archive/manifest/CSV checksums accompany the final lineage.

Train is `[2019-10-01, 2019-11-01)` and development holdout is
`[2019-11-01, 2019-11-15)`, UTC. M2's weights, mappings, eligibility, K=10,
candidate/repeat policies and fixed ALS/popularity implementation are unchanged.
Readiness must satisfy the current **100,000-interaction** and **1,000,000
all-train-user x train-item scoring-pair** caps. A positive population alone
is only a smoke guard; actual evaluation counts and coverage must be disclosed.

The raw sampler scans the supplied files, including timestamps outside the
development window to filter them. No final-window events are admitted to the
cohort or used as labels. Raw-source identity is size/mtime, not a full-source
checksum. Derived cohort CSV/Parquet/manifests have their own byte checksums.

## Producer commands

Run from the repository root containing `compose.yaml`. These are recorded
run identities; select a new run/attempt/output before repeating them.

```powershell
$project = 'm1-h02-20261117'
$codeSha = '22a17ff81c27b2e9835fb1224aea52a7058fcdd0'
$taskRoot = 'artifacts/cohort-h02-20261117'
docker compose -p $project run --rm -T dev python scripts/build_job_package.py --output "$taskRoot/package"
docker compose -p $project run --rm -T dev python -m ingestion.build_samples --mode cohort --input data/raw/2019-Oct.csv data/raw/2019-Nov.csv --output data/samples --config configs/cohort_h02_v1.yaml --run-id dev-cohort-h02-20261117 --attempt-id 01

$selectionPath = 'data/samples/run_id=dev-cohort-h02-20261117/stage=development_cohort/attempt_id=01/manifest.json'
$selection = Get-Content -LiteralPath $selectionPath -Raw | ConvertFrom-Json
$csvInputs = @($selection.output_checksums | ForEach-Object { $_.uri })
docker compose -p $project run --rm -T dev python -m processing.bronze_to_silver --input @csvInputs --input-manifest $selectionPath --output "$taskRoot/runs" --config configs/data_contract.yaml --run-id cohort-h02-20261117 --attempt-id 01 --code-sha $codeSha --python-package "$taskRoot/package/project.zip"

$silverStage = "$taskRoot/runs/run_id=cohort-h02-20261117/stage=bronze_to_silver/attempt_id=01"
docker compose -p $project run --rm -T dev python -m common.manifest --manifest "$silverStage/manifest.json"
$maxEvents = (Get-Content -LiteralPath "$silverStage/manifest.json" -Raw | ConvertFrom-Json).counts.silver_events
docker compose -p $project run --rm -T dev python scripts/check_ml_readiness.py --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als.yaml --serving-config configs/serving.yaml --max-events $maxEvents --output "$taskRoot/readiness.json"
docker compose -p $project run --rm -T dev python "$taskRoot/profile_silver.py" "$silverStage/manifest.json" "$taskRoot/coverage.json"
docker compose -p $project run --rm -T dev python scripts/build_silver_handoff.py --manifest "$silverStage/manifest.json" --output artifacts/handoffs/m1-h02-cohort-20261117/attempt-01
```

Check every native exit code. Readiness returns 0 when inspection succeeds
even with blockers: inspect `ready_for_current_als`, counts and checks before
fit. The serving diagnostic is not the reduced-comparison acceptance flag.
No model fitting is required to produce H02.

The packaging change only accepts completed `development_cohort` selections
in addition to the existing `etl_sample` path. Existing checksum checks,
repo-relative paths, immutable attempts and exclusion of unselected raw
sources remain. Regression exercises both selection types.

V2 uses the same CLIs and unchanged source package with these replacements:

| Parameter | V2 value |
|---|---|
| Sampling config | `configs/cohort_h02_v2.yaml` |
| Selection run ID | `dev-cohort-h02-v2-20261117` |
| Evidence/output root | `artifacts/cohort-h02-v2-20261117` |
| Silver run ID | `cohort-h02-v2-20261117` |
| Source package | `artifacts/cohort-h02-20261117/package/project.zip` (unchanged core source) |
| Run attempt | `01`, under the new v2 run IDs |
| Handoff output | `artifacts/handoffs/m1-h02-cohort-20261117/attempt-02` |

Keep v1 policy/manifests/data unchanged. Use the declared v2 selection paths
when supplying Silver inputs, the v2 Silver path for readiness/profile and the
actual Silver count for the readiness bound. Apply the same pre-fit gates.

V3 uses these additional replacements:

| Parameter | V3 value |
|---|---|
| Sampling config | `configs/cohort_h02_v3.yaml` |
| Selection inputs | Exact CSV URIs in the completed v2 selection's `output_checksums` |
| Selection run ID | `dev-cohort-h02-v3-20261117` |
| Evidence/output root | `artifacts/cohort-h02-v3-20261117` |
| Silver run ID | `cohort-h02-v3-20261117` |
| Source package | Same unchanged `artifacts/cohort-h02-20261117/package/project.zip` |
| Handoff output | `artifacts/handoffs/m1-h02-cohort-20261117/attempt-03` |

For the v3 extraction command, pass the parent CSV paths instead of original
raw files:

```powershell
$parent = Get-Content -LiteralPath 'data/samples/run_id=dev-cohort-h02-v2-20261117/stage=development_cohort/attempt_id=01/manifest.json' -Raw | ConvertFrom-Json
$parentCsvs = @($parent.output_checksums | ForEach-Object { $_.uri })
docker compose -p m1-h02-v3-20261117 run --rm -T dev python -m ingestion.build_samples --mode cohort --input @parentCsvs --output data/samples --config configs/cohort_h02_v3.yaml --run-id dev-cohort-h02-v3-20261117 --attempt-id 01
```

Then use v3's selected CSVs and manifest for the same Silver CLI, and v3 Silver
for validation/readiness/profile. The retention audit checks all events for
every retained user against parent v2. V1/v2 artifacts remain unchanged.

## Receiver procedure

The delivered handoff includes `silver-handoff.zip`, M2's unchanged
`project-source.zip` for consuming the data, `bundle.json`, `handoff.json`,
coverage/readiness evidence and this guidance. `bundle.json` describes the
data archive produced by the existing helper. The updated producer-only
bundler is supplied separately for review; ML consumption uses M2 source
commit `22a17ff` unchanged. Fetching source alone does not transfer data.

After verifying the archive hashes in `handoff.json`, start from a new empty
directory containing the delivered files. The handoff's `silver_manifest` selects
the actual delivered candidate; directory names on the recipient's machine
need not match M1's workspace name:

```powershell
if (Test-Path -LiteralPath source) { throw 'Use a new receiver directory' }
$delivery = Get-Content -LiteralPath handoff.json -Raw | ConvertFrom-Json
Expand-Archive -LiteralPath project-source.zip -DestinationPath source
# This fresh source has the same shared/data-config bytes recorded by H02.
Expand-Archive -LiteralPath silver-handoff.zip -DestinationPath source -Force
Set-Location source
$project = 'h02-receiver'
$silverStage = $delivery.silver_manifest -replace '/manifest[.]json$', ''
docker compose -p $project run --rm -T dev python -m common.manifest --manifest "$silverStage/manifest.json"
$maxEvents = (Get-Content -LiteralPath "$silverStage/manifest.json" -Raw | ConvertFrom-Json).counts.silver_events
docker compose -p $project run --rm -T dev python scripts/check_ml_readiness.py --input "$silverStage/silver" --input-manifest "$silverStage/manifest.json" --config configs/evaluation_protocol.yaml --als-config configs/als.yaml --serving-config configs/serving.yaml --max-events $maxEvents --output artifacts/h02-receiver-readiness-01.json
```

Compose mounts this extracted source alone at `/workspace`. Keep the recorded
relative paths; do not edit receipts or checksums to relocate them. Original
multi-GB raw files are not needed for this accepted-cohort replay. On M1 they
remain at `data/raw/...`; M2's original raw paths may differ.

After readiness and input acceptance, M2 runs the direct
`models.prepare_training_data` -> `models.run_als` commands documented in
[H01](../../ml/h01_local_handoff.md), with the H02 Silver above and a new ML
output/run/attempt. M2 owns the comparison and returns H03. M3 reviews the
profile/limitations and later performs the independent H04/F05 rerun.
