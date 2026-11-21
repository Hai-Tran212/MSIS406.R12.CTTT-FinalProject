# M3 Analytics and Recommendation Evaluation Report

**Status:** Technical report draft; owner review, official acceptance and final
submission freeze remain pending.

## 1. Executive summary

M3 reviewed four fixed recommendation methods on the same frozen development
protocol: weighted popularity, weighted user history plus popularity, implicit
ALS and a leave-scoring-user-out binary ItemKNN variant. The comparison uses 78
evaluation users, 100 eligible purchase-label pairs, 11,188 candidate items and
`K=10`.

Weighted history plus popularity has the strongest observed MAP@10 and Recall@10
on this cohort. ALS is second on MAP and has broader coverage than the simple
popularity baseline. ItemKNN has the largest observed catalog coverage but the
lowest ranking metrics in this fixed configuration. These are bounded development
results, not production-quality, population-wide, cloud-scale or final-test
claims.

## 2. Data and evaluation scope

The H02 v5 Silver input contains 60,925 events after 58 duplicate removals and
zero quarantined events. The development window is 2019-10-01 through
2019-11-15 under the declared cohort policy. Training contains 2,697 users,
21,331 positive weighted user-item pairs, 38,140 train events and 22,785
development holdout events.

The frozen evaluation population contains 78 users, 100 eligible purchase-label
pairs and 11,188 train-catalog candidate items. Of 212 raw holdout purchase
pairs, cold-user and cold-item rules leave the 100 eligible labels used here.
This warm development cohort is suitable for reproducible method comparison and
limitation analysis; it is not a representative estimate of the full source.

## 3. Methods and protocol

All methods use the same preparation manifest, item mapping, candidate catalog,
evaluation users, labels, seen-item policy, denominator and `K=10`. Missing
prediction users remain in the denominator with zero contribution. All four
methods produced complete ten-item lists for the 78 users.

- **Weighted popularity:** ranks items by summed training preference weight.
- **History + popularity:** ranks each user's training preferences first, then
  fills distinct remaining slots with weighted popularity.
- **Implicit ALS:** rank 8, ten iterations, regularization 0.1, alpha 40, seed
  42 and two user/item blocks, using the frozen producer result.
- **LSO binary ItemKNN + popularity:** leaves the scoring user's contribution
  out of item support/co-occurrence statistics, selects up to 50 neighbors per
  source item and fills remaining positions from weighted popularity. It is one
  fixed peer-only configuration, not a claim about all ItemKNN variants.

Scores are method-specific ranking scores and are not purchase probabilities.
No parameter tuning or cohort replacement was performed after seeing results.

## 4. Results

| Method | MAP@10 | Recall@10 | Coverage@10 | Missing users | Hit users | Label hits |
|---|---:|---:|---:|---:|---:|---:|
| Weighted popularity | 0.100631 | 0.247863 | 0.0894% | 0 | 21/78 | 21/100 |
| History + popularity | 0.186343 | 0.341346 | 3.3161% | 0 | 31/78 | 32/100 |
| LSO binary ItemKNN + popularity | 0.034633 | 0.111111 | 3.3518% | 0 | 10/78 | 11/100 |
| Implicit ALS | 0.112444 | 0.244658 | 1.5195% | 0 | 21/78 | 22/100 |

History + popularity leads the observed ranking metrics. ItemKNN covers 375
distinct items versus 371 for History + popularity, but recovers only 11 labels
versus 32; coverage alone therefore does not establish better recommendation
quality. These comparisons describe the fixed configurations and cohort only.

## 5. Reproducibility and M3 verification

The pinned Docker runtime uses Python 3.11.14, Spark 3.5.3, `local[2]`, 1g
driver memory and four shuffle partitions. The baseline H04 rerun used source
`9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e` and passed preparation/read-back and
comparison with tolerance `1e-6`.

M3 independently replayed the additional methods:

| Method | Source | M3 run | Result |
|---|---|---|---|
| History + popularity | `959b812c8c51551c9d0dd4928d03e70bb8e7449c` | `m3-history-popularity-v5-replay-20261121-01` | Producer/read-back PASS |
| LSO ItemKNN | `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c` | `m3-itemknn-v5-replay-20261121-04` | Producer/read-back/seven-table comparison PASS |

The History replay recomputed MAP `0.1863425925925926`, Recall
`0.34134615384615385` and coverage `0.03316052913836253` with zero missing
users. The ItemKNN replay recomputed MAP `0.03463319088319089`, Recall
`0.1111111111111111` and coverage `0.033518055058991775` with zero missing
users. Its seven semantic tables matched the producer receipt within `1e-6`.

The ItemKNN delivery declared 522 input files, while the receiver verified 484
and lacked 38 files from the referenced historical History overlay. M3 created
a separate History recovery run using the same source, H03 preparation and
config; its read-back passed. The recovery output is usable for local technical
analysis but does not restore the original M2 files or their hashes.

## 6. Acceptance boundary and limitations

This evidence does not validate BigQuery, Firestore, cloud orchestration,
production serving, full-source scalability or final-test access. The cohort is
small and warm-user filtered; no general population or causal claim is made.
Only one binary LSO ItemKNN configuration was evaluated. Bootstrap or overlap
analysis, where supplied by the producer evidence, is conditional on this fixed
cohort and does not establish confirmatory superiority.

`official_comparison=false` and `consumer_acceptance=pending_consumer_review`
remain unchanged until M1/M2/team review is recorded. M2 must review metrics,
tolerance and method interpretation; M1/M2 must resolve or explicitly account
for the 38-file delivery gap.

## 7. Evidence index

- Four-method producer analysis: `artifacts/handoffs/handoff-20261121/four_method_comparison_20261120.md`
- M3 replay report and identities: `docs/ml/m3_additional_methods_replay_20261121.md`
- M3 evidence JSON: `docs/ml/evidence/m3_additional_methods_replay_20261121.json`
- Baseline H04 commands/read-back/comparison: `artifacts/m3-h03-v5-rerun-20261119-02/`
- History replay: `artifacts/m3-history-popularity-v5-replay-20261121-01/`
- ItemKNN replay: `artifacts/m3-itemknn-v5-replay-20261121-04/`
- History recovery note: `artifacts/m3-history-popularity-v5-input-recovery-20261121-01/recovery-note.json`
- Data/environment review: `docs/ml/evidence/m3_data_environment_review_20261121.json`
- Four-method persisted analysis recovery: `docs/ml/evidence/m3_four_method_analysis_recovery_20261121.json`
