# H02 v5 — data, workload and provenance appendix

M1-08/F06, updated 20 November 2026. **Companion to the completed
[data/environment contribution](data_environment_en.md).** This appendix
supplies stable v5 data facts for M3 report assembly. Baseline H03 outputs,
M3 baseline H04 receipts and the added-method M2 producer are available.
M3's added-method replay remains pending; M1 smoke is retained as history.

## A. Source and selected data

| Quantity | V5 or source scope |
|---|---:|
| October source CSV bytes | 5,668,612,855 |
| November source CSV bytes | 9,006,762,395 |
| Combined source bytes, decimal units | 14,675,375,250 (approximately 14.68 GB) |
| Selected raw events / selected users | 60,983 / 3,693 |
| Silver / removed exact-field duplicates / quarantine | 60,925 / 58 / 0 |
| Active UTC dates | 45 (1 October–14 November 2019 inclusive) |
| Category IDs / category-code groups including unknown | 534 / 119 |
| Distinct products across the development window | 15,582 |
| View / cart / purchase / remove_from_cart Silver events | 58,498 / 1,446 / 981 / 0 |
| Unknown category-code events / zero-price events | 21,184 / 93 |

The raw/Silver reconciliation is `60,983 = 60,925 + 58 + 0`; event-type
counts sum to 60,925. Zero quarantine is a statement about the selected
cohort. Original source bytes were preserved and recorded by size/mtime;
the source CSVs were not completely hashed. The dataset attribution is in
the main contribution and [local data guide](../../../../data/README.md).

## B. Temporal split and eligibility

| Quantity | V5 |
|---|---:|
| Train Silver events: [2019-10-01, 2019-11-01) UTC | 38,140 |
| Holdout Silver events: [2019-11-01, 2019-11-15) UTC | 22,785 |
| Train users / train candidates / positive user-item interactions | 2,697 / 11,188 / 21,331 |
| Holdout purchase events / distinct user-item purchase pairs | 267 / 212 |
| Raw purchase-label users / excluded label users | 159 / 81 |
| Cold purchase-label users / cold purchase-label items | 65 / 40 |
| Cold-user pairs / cold-item pairs / both-cold pairs | 83 / 41 / 12 |
| Frozen evaluation users / eligible purchase pairs | 78 / 100 |
| Requested / effective K | 10 / 10 |

Pair exclusions overlap:
`212 - (83 + 41 - 12) = 100`.
User reconciliation is `159 - 81 = 78`. Activity overlap is a separate
measure: 963 users appear in both windows, 1,734 only in train and 996 only
in holdout, summing to 3,693. These are not purchase-label cold counts.

Training mappings and the 11,188-item catalog come only from positive
training interactions. Labels are distinct eligible purchases. Repeat
purchases remain allowed; missing lists contribute zero to the same frozen
denominator. Neither generating predictions nor excluding cold labels can
silently redefine the evaluation population.

## C. Selection and history evidence

| Step | Policy / observation |
|---|---|
| V4 selection | Hash canonical user-ID strings modulo 2,000; retain residues 0, 500 and 1,000 and complete development-window histories |
| V4 resource result | 134 eligible users × 16,058 candidates = 2,151,772 ALS pairs; above the 1,000,000 cap |
| V5 retention | Before v5 readiness/model fitting, declare residues 0–59 modulo 101 over immutable v4 cohort CSVs |
| History audit | Parsed-field multisets match the parent for all 3,693 retained users; no per-user event quota |
| V5 resource result | 78 × 11,188 = 872,664 ALS pairs; within the same cap |

The approximately 100-user goal was not fully reached. Hash retention was a
resource adjustment, not a guarantee of statistical adequacy. Aggregate
development-holdout diagnostics informed sizing, and EDA inspected that
holdout; do not describe it as untouched. Retention did not select individual
favorable labels or model scores. V5 reused the existing sampler/Silver path
and did not rescan the original sources independently.

All 45 development dates are active. The median activity is five events;
the top 37 users, the rounded-up top 1%, contribute 15.77% of events.
These observations and the 21,184 `unknown` category-code events limit
representativeness claims. Null normalization is not proof that raw fields
were complete.

## D. Runtime and measured workload

Both producers used Python 3.11.14, Java 11.0.29, Spark 3.5.3, UTC,
`local[2]`, driver setting `1g` and four shuffle partitions. The common
tag is `bigdata-project-runtime:0.1.0`; equal tags do not imply equal bytes.

| Producer scope | Docker CPU capacity | Docker memory capacity (bytes) | Image ID |
|---|---:|---:|---|
| M1 H02 production | 8 | 8,218,959,872 | `sha256:6f2061a3ba1887f2dfbdfbe19eb7c411f593084450822bcabb12a75b69fa1734` |
| M2 H03 production | 12 | 8,162,910,208 | `sha256:d23cb6b5cb0634991f2c076690e7dca0f264062180c1e75f0d1848d2e30cece4` |

CPU/memory capacities are the recorded H02/H03 host observations; the M1
read-back used the listed image. They are not peak consumption measurements,
and `local[2]` remains two local threads. M3's received read-back records
Spark settings; do not infer an unreported M3 host CPU/memory capacity.

| Stage and producer | Recorded stage duration (s) |
|---|---:|
| V4 cohort build from original CSVs — M1 | 1,111.545 |
| V5 retention from bounded v4 CSVs — M1 | 14.729 |
| V5 Silver processing — M1 | 82.229 |
| H03 preparation — M2 | 35.554 |
| H03 ALS/popularity comparison — M2 | 90.222 |
| Added History + Popularity stage — M2 | 62.039 |

H03 command wall times were 50.128 s for preparation and 104.984 s for
comparison, including startup overhead. Comparison-stage duration covers
both methods, evaluation, validation and I/O; it is not ALS-only fitting.
The rows above have different inputs/stage scopes and producer environments;
do not sum them into an observed end-to-end latency or claim speedup.
Peak RAM and a controlled scalability benchmark were not measured. The added
M2 stage's command wall time was 72.844 s; separate read-back took 51.668 s.
Neither replaces the original H03 timings or M1's historical smoke record.

ALS evaluation-only scoring uses 872,664 user-item pairs. Historical
all-train generation would require `2,697 × 11,188 = 30,174,036` pairs.
The additive History + Popularity implementation uses 872,664 only as a
conservative admission guard and expands 78 × 10 = 780 global top-K fallback
entries before deduplication. Do not label the guard as its actual exhaustive
scoring work. Training remains within the unchanged 100,000-interaction cap.

## E. Evidence map and acceptance

| Claim | Versioned source / reference |
|---|---|
| Source sizes, v4/v5 policy snapshots, reconciliation, coverage, history audits, runtime and timings | [Expanded H02 evidence](../../evidence/h02-expanded-cohort-20261118.json): `original_sources`, `attempts`, `coverage`, `runtime` |
| Exact data/config/package identities | [V5 inventory](../inventory/current_v5.md) and [H02 execution record](../../ingestion/h02_v4_results.md) |
| H03 preparation populations, comparison counts, M2 runtime and durations | [H03 evidence](../../../ml/evidence/h03_v5_20261119.json) |
| Baseline source/commands/metrics/tolerance and M3 rerun references | [H04](../reproduction/h04_draft.md) |
| M3 receipt identity checks and M1 message delivery status | [M1 H04 review](../../evidence/h04-v5-review-20261119.json) |
| M1 data acceptance | [M1 acknowledgement](../reproduction/h04_m1_acknowledgement_20261119.md) |
| Additional-method scope, ordinal scores, guards and non-official M1 smoke | [History + Popularity handoff](../../../ml/history_popularity.md) |
| Added-method official M2 producer, comparison and timings | [M2 extension evidence](../../../ml/evidence/history_popularity_v5_20261120.json), execution `959b812` |
| M1 extension receive/read-back and new baseline owner-status follow-up | [20 November review](../../evidence/h03-h04-history-review-20261120.json) |
| M3 replay source/input/commands and expected three-method results | [Extension H04](../reproduction/h04_history_popularity_20261120.md) |

The selected Silver manifest SHA-256 is
`db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1`.
The H03 preparation manifest SHA-256 is
`a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`.
H02 producer source is `6c77ea1` plus policy snapshots; baseline H03/M3 H04
execution source is `9ed413c`. The added-method M2 execution source is
`959b812`. Keep these identities when citing historical runs.

M1 data/cohort acceptance is recorded, and the user confirmed sending it to
M3 on 19 November. M3's baseline rerun
`m3-h03-v5-rerun-20261119-02`/`01` reports matching preparation and ordered
recommendations with differences empty and scalar tolerance 1e-6.
M1 checked the compact receipts; M3 retained its refit model/Parquet payloads.
M2's accepted baseline ML declaration was received on 20 November in an
attachment named `M2_ACK_DRAFT.txt`, limited to supplied-receipt review.
Its wording/delivery distinction is retained in the new follow-up; no old
receipt or config acceptance flag was rewritten. M2's added-method producer
is complete, while M3's replay/ACK of that method is still separate.

## F. Assembly notes for M3 — outside report prose

- Use the main contribution for the data/method/environment text and these
  tables for detailed scope. They match section 2 counts in the supplied M3
  report draft; no v5 data recomputation is needed.
- Write the cutoff as `[2019-10-01,2019-11-15) UTC`, not an ambiguous
  “through 15 November”. Add the holdout-informed sizing/EDA disclosure to
  the draft's limitations section.
- Label the existing baseline coverage column as a fraction, or convert it
  consistently to percent. H03 ALS/popularity fractions 0.0151948516 and
  0.0008938148 correspond to approximately 1.519485% and 0.089381%.
- Source v5 data figures from `artifacts/cohort-h02-v5-20261118/eda/attempt-01/`.
  The versioned `docs/ml/figures/h02_20261117/` figures describe historical v3;
  do not relabel them as v5 or treat a bounded source prefix as full-source EDA.
- Update acceptance wording to distinguish M1 data acceptance, M3 baseline
  rerun, M2's received baseline-review declaration and the pending new replay.
- Use [M2's three-method manuscript](../../../ml/three_method_comparison_20261120.md)
  for the producer results/discussion now available. Add the new M3 replay
  references after execution; do not substitute M1 smoke or imply completed
  added-method F05. The third-method coverage fraction is 0.0331605291,
  approximately 3.316053%.
