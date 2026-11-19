# H02 v5 — data and workload appendix

M1-08/F06 report draft, 18 November 2026. V5 is the technically verified
input package sent to M2 according to the user's delivery confirmation.
This appendix describes data/readiness, not completed v5 model comparison.

## Observed cohort and evaluation population

| Quantity | V5 |
|---|---:|
| Selected raw events / users | 60,983 / 3,693 |
| Silver / duplicates / quarantine | 60,925 / 58 / 0 |
| Active UTC dates | 45 |
| Category IDs / category-code groups including unknown | 534 / 119 |
| Distinct products across the development window | 15,582 |
| View / cart / purchase events | 58,498 / 1,446 / 981 |
| Train / holdout Silver events | 38,140 / 22,785 |
| Train users / candidate items / interactions | 2,697 / 11,188 / 21,331 |
| Holdout purchase events / distinct purchase pairs | 267 / 212 |
| Raw label users / excluded label users | 159 / 81 |
| Frozen evaluation users / eligible purchase pairs | 78 / 100 |
| Eval-only generation users / scoring pairs | 78 / 872,664 |

Reconciliation is `60,983 = 60,925 + 58 + 0`. Activity overlap is 963 users
in both windows, 1,734 train-only and 996 holdout-only users. These activity
populations differ from the purchase/candidate-based evaluation population.

Cold diagnostics identify 65 users and 40 items. Pair exclusions overlap:
`212 - (83 cold-user pairs + 41 cold-item pairs - 12 both-cold pairs) = 100`
eligible pairs. The 81 excluded label users remain visible in reporting;
they are not removed after inspecting model prediction success.

## Selection, history and budget tradeoff

V4 used `pmod(xxhash64(canonical_BIGINT_user_as_string), 2000)` in
`[0,500,1000]`, retaining every selected-user event in
`[2019-10-01,2019-11-15)` UTC from the two original CSVs. Its 134 eligible
users and 16,058 candidates implied 2,151,772 eval-only pairs, exceeding
the unchanged 1,000,000-pair limit.

Before model fitting or v5 readiness, v5 was declared as retention of residues
0–59 modulo 101 from the immutable v4 raw cohort. Existing sampler/Silver
code was reused. Raw-field multiset audits confirmed complete histories for
all retained users. V5 did not independently rescan the original sources.

The approximately 100-user planning target was not fully reached: v5 has
78 users, compared with 11 in v3. This is a resource tradeoff, not a claim of
statistical adequacy. Aggregate development-holdout diagnostics informed
sizing; no model-quality metrics or individual favorable labels selected
the retained users. The resulting evidence remains development evaluation.

Eval-only generation preserves all positive training interactions, train
factors and the candidate catalog. The current request requires
`78 * 11,188 = 872,664` pairs. Historical all-train generation would require
30,174,036 pairs. MAP@10, Recall@10 and coverage@10 use the frozen evaluation
population in either mode; generation diagnostics have a different scope.

## Coverage and limitations

The cohort covers all 45 development dates, but date/category counts and hash
sampling do not establish representativeness. `unknown` category code occurs
in 21,184 events. Median activity is five events per user; the 37 most active
users contribute about 15.77% of events. The 93 zero-price events are valid
under the existing data contract. Normalized null checks do not imply the
original sources had no missing values.

The current runtime is local Spark, with no cloud or serving requirement.
Docker capacity and driver settings are recorded in the inventory; peak
memory has not been measured. H03 reports a comparison receipt duration of
90.222033 seconds, covering both methods, validation and I/O; it is not an
ALS-only fit timer. Sampling/Silver/EDA timers are not model fit time.

## Evidence and remaining results

Producer checks and a clean-copy receiver rehearsal matched data/readiness
counts, scope and workload. The receiver had no original multi-GB CSVs.
This transfer rehearsal is not M3's independent comparison rerun.

The [H03 baseline](../../../ml/h03_v5_baseline_20261119.md) now supplies model
outputs, metrics and timing. [H04](../reproduction/h04_draft.md) records exact
reproduction commands, expected results and absolute metric tolerance 1e-6.
M3 supplied independent-refit receipts reporting matching preparation and
ordered recommendations. M1 accepted the data/cohort scope; M2's ML
acknowledgement remains separate. Keep the [v3 appendix](cohort_v3_en.md) as
history; do not combine its provisional/model observations with v5 counts.
Source/config/data identities and the moved ZIP checksum are listed in
[the v5 inventory](../inventory/current_v5.md). Exact observations are in
[expanded H02 evidence](../../evidence/h02-expanded-cohort-20261118.json).
