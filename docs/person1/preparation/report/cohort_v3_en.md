# H02 v3 — technical cohort appendix

Historical data appendix for M1-08. This is the v3 input/preparation evidence,
not a final model-results section. The expansion proposal is under review;
v3 has not been selected as the official comparison input under that proposal.

## Observed data and population

| Quantity | H02 v3 |
|---|---:|
| Selected raw events / users | 8,419 / 567 |
| Silver / duplicates / quarantine | 8,412 / 7 / 0 |
| Active dates | 45 |
| Category IDs / category-code groups including unknown | 312 / 94 |
| View / cart / purchase events | 7,957 / 241 / 214 |
| Train / holdout Silver events | 5,388 / 3,024 |
| Train users / candidate items / interactions | 410 / 2,380 / 3,017 |
| Raw holdout label users / excluded label users | 25 / 14 |
| Evaluation users / eligible purchase pairs | 11 / 15 |
| Cold users / items in distinct holdout purchase pairs | 9 / 11 |
| Current all-train projected scoring pairs | 975,800 |

Reconciliation is `8,419 = 8,412 + 7 + 0`. Cold-user and cold-item counts
can overlap; they must not be added as if mutually exclusive exclusions.

## Sampling and checksum scope

V2 used hash modulo 20,000 with buckets `[0, 5000, 10000]`. V3 retained
residues 0–95 modulo 101 from the immutable v2 cohort CSVs, using the existing
sampler and preserving all retained-user events. The inherited extraction
window is `[2019-10-01, 2019-11-15)` UTC from the two supplied source files.
V3 is a derived-cohort replay, not a new independent extraction from the
original source files.

Aggregate development-holdout readiness influenced cohort sizing. No model
was fitted to select these policies. This must be disclosed, and the evidence
remains development evaluation. The source sampler inspected timestamps to
filter the window; no claim is made that it never read source bytes after
the cutoff. The ML input excludes final-window events.

## M2 review evidence

The received M2 packet reports successful input/lineage checks, EDA,
preparation and five-table read-back on v3. These are M2-provided observations,
not a fresh run performed for this document. The packet reports approximately
37.16% unknown category-code events and 17.74% of events from the six most
active users. These describe skew within v3, not whole-source coverage.

M2 recorded preparation command wall time of 57.09 seconds. That is a
preparation measurement on M2's machine, not ALS/comparison time or a
controlled cross-machine benchmark. No model was fitted in the review.

## Interpretation and pending results

Eleven users provide a small evaluation population, with approximately 9.09%
weight per user in macro-averaged metrics. Technical readiness alone does
not establish broad model quality or sample representativeness. The proposed
100–200-user goal has not been adopted as a statistical minimum.

| Item | State |
|---|---|
| V3 data reconciliation and producer readiness | Observed in M1 H02 evidence |
| V3 EDA/preparation on M2 | Reported with artifacts in the received M2 packet |
| ALS/popularity metrics, model and predictions | Not produced by these tasks |
| Eval-only generation | Proposed by M2; not implemented in the received packet |
| Final comparison cohort / frozen identities | Pending review and the selected experiment |
| M3 independent comparison rerun | Pending H04 and actual comparison outputs |

Sources: [M1 evidence](../../evidence/h02-cohort-validation.json),
[H02 handoff](../../ingestion/h02_cohort_handoff.md) and the received packet
`m2-h02-review-20261117.zip` (`receiver/docs/ml/h02_review_handoff_20261117.md`,
EDA evidence and preparation read-back). Packet identity is listed in the
[inventory](../inventory/current_v3.md). Keep this appendix as v3 history
when a new cohort is selected.
