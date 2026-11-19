# Weighted User History + Popularity — M1 to M2

User-authorized priority 2, 19 November 2026. This is an additive development
experiment requested after the fixed H03 v5 ALS/popularity baseline. It does
not replace the combined plan's required two-model baseline or reopen tuning,
cohort selection, serving or final-test access. M1 implements; M2 reviews ML
semantics and runs the experiment; M3 reviews/reproduces its new outputs.

## Fixed method

Inputs are the exact five H03 preparation tables. The ranking function receives
only positive **train** interactions, the train item mapping and requested users.
All train interactions contribute to the existing weighted-popularity fit;
generation uses the same frozen evaluation users as H03. Labels enter only the
existing `evaluate_ranking` after predictions have been built.

1. Rank each user's history by aggregated train preference descending, then
   raw `product_id` ascending. Keep at most effective K.
2. Fill remaining slots from existing weighted popularity: sum of all train
   preferences, score descending/raw product ID ascending. Remove history
   duplicates. Repeat purchases remain allowed under the original protocol.
3. With effective K=m, history rank r has exported score `2*m-r+1`; popularity
   rank r has `m-r+1`. These are ordinal priority scores, not probabilities or
   the original preference values. Their separate ranges preserve history
   priority and the shared evaluator's score-descending order.

Global top m fallback is sufficient: a history with h<m items excludes at most
h of those m, leaving at least m-h fallback items. This also covers no-history
users, although the official frozen evaluation users are warm. Histories with
at least m items require no fallback. Raw-ID ties are decided before exporting
the priority score; repartitioning must not change the lists.

Prepared preferences aggregate event weights 1/3/5/0. This method does not use
event order, recency, sessions or event-type transitions. Do not describe it as
a recency/funnel model. It can recommend only train-history items plus popular
train candidates; coverage alone is not discovery, long-tail or revenue value.
The method/config is fixed before the M1 v5 smoke; no holdout-driven tuning.

## Module/config/output boundary

- Config: [history_popularity.yaml](../../configs/history_popularity.yaml).
- Ranking: [history_popularity.py](../../src/models/history_popularity.py).
- Stage/validator: [run_history_popularity.py](../../src/models/run_history_popularity.py).
- Persisted read-back: [read_history_popularity.py](../../src/models/read_history_popularity.py).
- Tests: [test_history_popularity.py](../../tests/models/test_history_popularity.py).

No existing ALS, popularity, preparation, evaluator, adapter or shared protocol
code/config is changed. Protocol `strategy=baseline_only` remains the historical
contract used to validate data/evaluation invariants; the extension is declared
here and in its own config, not silently presented as an existing accepted model.

The new stage `history_popularity_development` writes `item_scores`, `predictions`,
`per_user_metrics`, `metrics.json` and `manifest.json` to a new attempt. The three
tables use existing schemas; join indexed IDs to the unchanged mappings for
raw-ID examples. No new serving export or model-factor format is required.

Limits remain 100,000 train interactions and 1,000,000 candidate pairs. Here
`candidate_pairs=U_eval*I` is a conservative admission guard, **not** the number
of pairs actually scored. `fallback_pairs=U_eval*effectiveK` counts the bounded
global top-K expansion before duplicate removal. History processing reads at
most the bounded train interactions; no exhaustive user-by-catalog scoring.
For v5: 21,331 interactions, 78 users, 11,188 candidates, candidate guard
872,664, fallback expansion 780. The catalog and evaluation denominator stay fixed.

## Exact input and source identity

Use preparation manifest
`artifacts/m2-h03-v5-20261119/run_id=m2-h03-v5-20261119/stage=ml_preparation/attempt_id=01/manifest.json`,
SHA-256 `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`.
It binds original v5 Silver SHA-256
`db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1`.
The H03 overlay ZIP hash is
`f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745`.
It has the five preparation tables and their referenced bounded data/lineage.

Implementation base: `629a84e98c40a5ddf7852e5ae791ff007f7c3f62` (H03 docs over
execution source `9ed413c`). Unchanged ML source/config bytes are inherited
from that base. Before a publishing commit, `code_sha` records this Git base,
not a claim that the new files are committed there: `implementation_files`
records exact SHA-256/bytes of the two extension execution modules, and the
delivery source ZIP/inventory pins the complete working snapshot. Keep that
distinction in results. A later committed run records its actual full Git SHA.

Use Python 3.11.14, Java 11.0.29, Spark 3.5.3, UTC, `local[2]`, driver setting
1g and shuffle partitions 4 in `bigdata-project-runtime:0.1.0`. Record the image
ID actually used; matching tags alone do not establish image-byte equality.

## Commands for M2

Run from the delivered source root containing `compose.yaml`, with the original
H03 data overlay extracted at that root. Compose mounts it at `/workspace`.
Original monthly CSVs are not needed. Check delivery checksums/inventory first.
The old H03 `verify_delivery.py` source inventory expects source `9ed413c`;
do not use that inventory to validate this extended source tree.

```powershell
$codeSha = '629a84e98c40a5ddf7852e5ae791ff007f7c3f62' # Delivered working snapshot base; see source ZIP/inventory.
if (Test-Path -LiteralPath '.git') {
    $codeSha = (git rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve the execution commit' }
}
$prep = 'artifacts/m2-h03-v5-20261119/run_id=m2-h03-v5-20261119/stage=ml_preparation/attempt_id=01'
$runId = 'm2-history-popularity-v5-20261119'
$output = "artifacts/$runId"
$comparison = "$output/run_id=$runId/stage=history_popularity_development/attempt_id=01"
if (Test-Path -LiteralPath $output) { throw 'Use a new run/output namespace' }
$ErrorActionPreference = 'Continue'
docker compose -p $runId run --rm -T dev python -m models.run_history_popularity --input $prep --input-manifest "$prep/manifest.json" --output $output --config configs/history_popularity.yaml --run-id $runId --attempt-id 01 --code-sha $codeSha --storage local
if ($LASTEXITCODE -ne 0) { throw 'History baseline failed; preserve attempt and logs' }
docker compose -p $runId run --rm -T dev python -m models.read_history_popularity --manifest "$comparison/manifest.json" --output "$output/readback-01.json"
if ($LASTEXITCODE -ne 0) { throw 'Persisted prediction/metric read-back failed' }
```

Both CLIs are development/local only. Existing owner preparation validation
rechecks immutable protocol/input bytes; this stage checks its config,
popularity config, extension source hashes, output inventory and frozen counts.
The stage validates read-back before publishing its manifest; the second CLI
independently reloads persisted predictions, recomputes scalar/per-user metrics
using the same evaluator and writes a new validation receipt without refitting.
Failed attempts do not publish completed manifests and cannot be overwritten.

## Expected checks and return to M1/M3

Fixture expectations are hand-calculated in the tests. On v5 expect 78
prediction rows and 78 per-user rows, ten distinct ordered items per user,
missing=0, 100 eligible labels, and the same 11,188-item train catalog.
M1 smoke is implementation evidence, not M2's official experiment or M3 F05.
No expected improvement over ALS/popularity is assumed.

Return source snapshot/commit and config/input identities, completed manifest,
three tables, metrics, logs and read-back receipt. Add a third row to the H03
comparison using the same frozen protocol; retain both original baseline rows
and their original provenance. Do not send the new stage to the old ALS-only
validator, serving adapter or two-method M3 reviewer unchanged.

For a later independent rerun, exact counts/input/config and ordered item lists
must match; use the same absolute scalar metric tolerance 1e-6 as H03 for
comparison, investigating ties/differences. No model/Parquet byte equality is
required. Update H03/H04 and M3 evidence/report only after actual new outputs.
Keep the bounded-cohort/holdout-informed sizing disclosures and sealed final test.

## M1 implementation smoke — 19 November 2026

Fixed-method run `m1-history-popularity-v5-20261119`, attempt `01`, completed
on the exact preparation above. Both in-stage disk read-back and a separate
`models.read_history_popularity` command passed. All 78 users have ten distinct
ordered recommendations; missing=0. The five original preparation tables and
both original comparison outputs remain unchanged.

| MAP@10 | Recall@10 | Coverage@10 (fraction) |
|---:|---:|---:|
| 0.1863425925925926 | 0.34134615384615385 | 0.03316052913836253 |

Coverage is 3.316053%, not 0.033160529%. The stage receipt duration was
81.990180 seconds, including ranking, evaluation, validation and I/O. This
single run does not establish runtime superiority, significance or business
lift. Sixteen focused tests passed; common regression verification is recorded
in the delivered implementation evidence. M2 still runs/acknowledges the new
experiment; this smoke is not M3's independent rerun of the extra method.
