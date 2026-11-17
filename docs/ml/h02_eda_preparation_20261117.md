# H02 v3: M2 development EDA and preparation

Executed on 17 November 2026. **Code synchronization, development EDA and
preparation completed; model fitting and comparison have not been run.**
Machine-readable aggregates, identities and checks are in
[the evidence record](evidence/h02_eda_preparation_20261117.json).

## Source, input and execution scope

M2 was fast-forwarded from `22a17ff` to
`eeb9e52fda2f54159ddbbb61318c3c6cb597f908`, matching fetched `origin/main`.
The local M2 branch is one commit ahead of its remote; no push was performed.
The existing `.gitignore` and manual `AGENTS.md` changes were preserved.
The managed Repowise header subsequently updated its indexed commit from
`22a17ff` to `eeb9e52`; no manual instruction text changed.

The execution workspace is isolated from both the working checkout and the
incoming handoff:

```text
artifacts/m2-h02-development-20261117/attempt-01/receiver/
```

It contains an archive of the exact Git base, unchanged H02 parent/primary
payloads, and separately checksummed new EDA utilities. Preparation uses the
unchanged implementation at `eeb9e52`. `workspace.json` beside the receiver
records source archive and utility identities. At execution and packet creation,
new utilities and this document were working-tree additions, separate from that
base commit. The later checkpoint commit versions this work without changing
the recorded source base or immutable execution artifacts.

Only development Silver files in `[2019-10-01, 2019-11-15)` UTC were selected,
hashed and read through the existing ML input guard. No original multi-GB CSV
scan, final-test read, serving export or cloud execution occurred. The incoming
folder was left unchanged. Its previously verified v2-to-v3 lineage is the
basis for the retained-history claim; this run does not independently replay
extraction from the complete original source.

Input Silver manifest SHA-256:
`2b031731e13e1c4ed21c9b6855ced9bdede90084674d873c83d3aba9552ac0a6`.

## Descriptive results

| Quantity | Whole development cohort | Train | Holdout |
|---|---:|---:|---:|
| Events | 8,412 | 5,388 | 3,024 |
| Active users | 567 | 410 | 288 |
| Distinct products | 3,421 | 2,380 | 1,415 |
| Active UTC dates | 45 | 31 | 14 |
| View events | 7,957 | 5,096 | 2,861 |
| Cart events | 241 | 125 | 116 |
| Purchase events | 214 | 167 | 47 |

Users/products overlap across windows, so window distinct counts do not add
to whole-cohort distinct counts. There are **131 users in both windows**,
279 train-only users and 157 holdout-only users. These are activity populations;
the evaluation population below applies additional purchase/candidate rules.
The training window ends exclusively at `2019-11-01T00:00:00Z`; holdout begins
at that instant and ends exclusively at `2019-11-15T00:00:00Z`.

![Daily events](figures/h02_20261117/daily_events.png)

All 45 development days are present. Blue bars are train and orange bars are
holdout. Counts alone do not establish that the cohort represents the full
source, and the windows have different lengths, so raw totals are not a direct
comparison of daily rates.

![Event types](figures/h02_20261117/event_types.png)

Views account for approximately **94.59%** of events; purchases account for
2.54%. Implicit feedback is therefore dominated by browsing. The fixed
view/cart/purchase weights remain **1/3/5**; EDA did not change them or select
users based on labels/model performance. An event ratio is not a conversion
rate or a causal estimate.

### User activity and category quality

Median events per user is **5**, versus mean **14.84**; the maximum is **391**.
The 90th/99th rank quantiles are 32/152 events. The six most active users
(top 1% rounded up) contribute **17.74%** of all events. Aggregate event-level
patterns therefore give more weight to highly active users.

![User activity](figures/h02_20261117/user_activity.png)

There are **312 category IDs** and **94 category-code groups**, including the
normalized `unknown` group. `unknown` accounts for **3,126 events (37.16%)**;
`electronics.smartphone` accounts for 1,948 events (23.16%). The other named
category-code groups number 93. No actual null values were observed in the
typed Silver columns; this does not mean the raw source had no missing values,
because normalization supplies placeholders.

![Category codes](figures/h02_20261117/category_codes.png)

### Price distribution

| Event-weighted price statistic | Value, source units |
|---|---:|
| Minimum / maximum | 0 / 2,573.79 |
| Mean / sample standard deviation | 292.36 / 352.06 |
| p25 / median / p75 | 69.11 / 169.92 / 362.43 |
| p95 / p99 | 1,003.58 / 1,747.73 |
| Zero-price events | 9 |

Mean exceeding median and the upper quantiles indicate a right-skewed price
distribution. Train and holdout medians are 170.89 and 169.63 respectively;
this descriptive similarity is not a distribution-equivalence test. Zero
prices are allowed by the contract and were retained. Prices describe event
rows, not independent products, order totals or revenue. Currency is not
inferred here. Quantiles use Spark rank quantiles with `relativeError=0` on
this bounded input.

![Price bands](figures/h02_20261117/price_distribution.png)

Price bars show event counts in unequal-width intervals; they are not a
probability-density histogram. The first interval contains nine zero prices
and six strictly positive prices below one source unit.

## Preparation outputs and independent consumer checks

Preparation completed with an owner-validated receipt and exact read-back
against the in-memory expected frames. A subsequent, separate Spark process
verified the receipt/checksums and read all five persisted tables:

| Output table | Rows |
|---|---:|
| `train_interactions` | 3,017 |
| `user_mapping` | 410 |
| `item_mapping` | 2,380 |
| `development_labels` | 11 |
| `evaluation_users` | 11 |

Train interactions are positive weighted user-item aggregates. Their total
preference is **6,306**, independently reconciled as
`5,096 × 1 + 125 × 3 + 167 × 5`. Train mappings/candidate catalog are built
only from positive train events; holdout events do not change them.

Holdout has 47 purchase events, 35 distinct purchase pairs and 25 raw label
users. Cold diagnostics report nine cold users, 11 cold items, 11 cold-user
pairs, 11 cold-item pairs and two pairs cold on both sides. Thus
`35 - (11 + 11 - 2) = 15` eligible purchase pairs remain. The evaluation
population contains **11 users**, with **14 raw label users excluded**.

The independent read-back confirmed:

- All five actual schemas and row counts match the receipt and prior readiness.
- Interaction indices refer to the persisted user/item mappings.
- Labels refer only to candidate items and contain no repeated relevant item.
- Label users equal the separately persisted evaluation-user table, with no
  duplicate evaluation user; all 15 eligible pairs survive serialization.
- Train preference sum matches EDA event counts and the fixed weights.

Frozen evaluation-user index-list SHA-256:
`937bda7f895cd00f952b458cb7507e69723027ff56dc1d8f59d39e463a1d8dff`.
This identifies the population in this preparation snapshot; it does not claim
the team's later experiment freeze or M3 acceptance has already occurred.

Preparation receipt SHA-256:
`354e8cb7f0101cfa074d3e3c694f72fc665bde5191328bc85084e2f7378ae875`.

Host location of the receipt, relative to repository root:

```text
artifacts/m2-h02-development-20261117/attempt-01/receiver/
  artifacts/m2-h02-development/run_id=m2-h02-development-20261117/
    stage=ml_preparation/attempt_id=01/manifest.json
```

Keep this receiver mounted at `/workspace` when consuming the receipt: recorded
absolute artifact references resolve within that workspace. Do not mount the
repository root in its place or edit receipt paths/checksums.

## Measured runtime and validation

| Operation | Measured elapsed time |
|---|---:|
| EDA Docker command, including startup | 62.54 s |
| EDA internal timer, including Spark initialization | 59.85 s |
| Preparation Docker command, including startup | 57.09 s |
| Preparation stage internal timer, excluding Spark initialization | 39.95 s |
| Independent preparation read-back Docker command | 29.23 s |
| New EDA boundary/aggregation regression test | 1 passed in 15.79 s |

Black and Flake8 passed for the three new Python files. The regression checks
the exact train/holdout boundary, price-bin edges, event-weighted mean/median,
activity histogram and user overlap against a hand-calculated fixture.
The five PNG plots were visually inspected; SVG exports and six aggregate
CSV tables are also available under the ignored receiver EDA directory.
The full repository test suite was not repeated because ML code was unchanged.

Runtime: pinned image `bigdata-project-runtime:0.1.0`, image SHA-256
`d23cb6b5cb0634991f2c076690e7dca0f264062180c1e75f0d1848d2e30cece4`,
Spark 3.5.3, `local[2]`, UTC, driver memory 1g, shuffle partitions 4.
Plot rendering used host Python 3.13.7 / Matplotlib 3.10.8 and did not alter
the pinned ML environment. Peak memory and scaling were not measured.

## Reusing the workspace

From repository root, enter the receiver above before invoking Compose.
EDA script: [profile_development_silver.py](../../scripts/profile_development_silver.py).
Renderer: [render_development_eda.py](../../scripts/render_development_eda.py).
Both create new outputs and reject overwriting an existing attempt.

The following illustrates a **new rerun**, not a command needed to finish
the already completed attempt. Preserve all native exit codes when running:

```powershell
Set-Location 'artifacts/m2-h02-development-20261117/attempt-01/receiver'
$silver = 'artifacts/cohort-h02-v3-20261117/runs/run_id=cohort-h02-v3-20261117/stage=bronze_to_silver/attempt_id=01'
docker compose -p m2-h02-development-20261117 run --rm -T dev python scripts/profile_development_silver.py --input "$silver/silver" --input-manifest "$silver/manifest.json" --max-events 8412 --output artifacts/m2-h02-development/eda/attempt-02
if ($LASTEXITCODE -ne 0) { throw 'EDA failed' }
docker compose -p m2-h02-development-20261117 run --rm -T dev python -m models.prepare_training_data --input "$silver/silver" --input-manifest "$silver/manifest.json" --output artifacts/m2-h02-development --config configs/evaluation_protocol.yaml --run-id m2-h02-development-20261117 --attempt-id 02 --code-sha eeb9e52fda2f54159ddbbb61318c3c6cb597f908
if ($LASTEXITCODE -ne 0) { throw 'Preparation failed' }
```

## Interpretation and next dependency

The input is technically ready for the direct ALS/popularity comparison:
3,017 interactions are below the 100,000 cap and projected all-train scoring
is `410 × 2,380 = 975,800` pairs, below the 1,000,000 cap. Actual model/scoring
time has not been measured. Serving's 20-user diagnostic is irrelevant to this
reduced path; use `models.run_als` with this preparation, rather than the
serving-export orchestration in `models.run_ml`.

Following review on 17 November, M2 defers the official comparison on v3 while
the team agrees a larger evaluation cohort and feasible generation budget.
The proposed 100–200 eligible-user target is a planning proposal, not an agreed
acceptance threshold or evidence of statistical adequacy. Generation scoped
to all frozen evaluation users is proposed but not implemented; the current
caller/guards/validators still assume all-train generation. See the
[M1/M3 review handoff](h02_review_handoff_20261117.md) for owners and decisions.

Existing v3 outputs remain valid evidence of data/preparation correctness.
Preserve this snapshot; rerun EDA/preparation on the new cohort before official
model comparison and H03. Keep fixed candidates/K/weights and missing
prediction policy. M3's coverage/fairness review and final reproduction remain
pending. The development holdout has been inspected during sampling diagnostics
and EDA; it must not be described as an untouched final test. No cohort,
threshold, hyperparameter or ML implementation was changed by this review.
