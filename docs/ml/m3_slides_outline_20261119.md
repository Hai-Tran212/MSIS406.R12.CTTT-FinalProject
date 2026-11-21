# M3 Presentation Outline — Four-Method Recommendation Evaluation

Use “technical result” throughout the presentation. Replace it with “official
result” only after M1/M2/team acceptance is recorded.

## Slide 1 — Problem and M3 responsibility

- Compare four recommendation methods under one frozen protocol.
- M3 validates evidence, metrics, reproducibility, interpretation and limits.
- Deliverable: traceable development evidence, not a production-quality claim.

## Slide 2 — Data scope

- H02 v5 Silver: 60,925 events; 58 duplicates removed; zero quarantined.
- Window: 2019-10-01 to 2019-11-15.
- 78 evaluation users, 100 eligible labels, 11,188 candidate items.
- Explicitly state that this is a bounded warm development cohort.

## Slide 3 — Evaluation design

- Same labels, candidate catalog, item mapping, `K=10` and denominator.
- 872,664 scoring pairs; missing users contribute zero.
- Training: 2,697 users and 21,331 positive weighted pairs.
- Cold/excluded counts remain visible in the preparation evidence.

## Slide 4 — Four methods

- Weighted popularity.
- Weighted user history plus popularity fallback.
- Implicit ALS.
- One disclosed LSO binary ItemKNN plus popularity fallback.

## Slide 5 — Main metrics

| Method | MAP@10 | Recall@10 | Coverage@10 |
|---|---:|---:|---:|
| Weighted popularity | 0.100631 | 0.247863 | 0.0894% |
| History + popularity | 0.186343 | 0.341346 | 3.3161% |
| LSO ItemKNN + popularity | 0.034633 | 0.111111 | 3.3518% |
| ALS | 0.112444 | 0.244658 | 1.5195% |

Speaker point: History leads MAP/Recall; ItemKNN has the highest coverage but
the lowest ranking metrics in this fixed run.

## Slide 6 — Interpretation

- History improves observed ranking recovery over the simple popularity baseline.
- ALS remains competitive and has broader coverage than popularity.
- ItemKNN coverage does not translate into label recovery here.
- Do not compare raw score magnitudes across model families as probabilities.

## Slide 7 — Reproducibility

- Baseline H04 source: `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`.
- History replay source: `959b812c8c51551c9d0dd4928d03e70bb8e7449c`.
- ItemKNN replay source: `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c`.
- Docker: Python 3.11.14, Spark 3.5.3, `local[2]`.
- Read-back and ItemKNN semantic comparison passed at tolerance `1e-6`.

## Slide 8 — Limitations and acceptance

- No cloud, Firestore, BigQuery, production-serving or final-test acceptance.
- Bounded cohort; no representativeness or causal claim.
- One ItemKNN configuration only.
- M2 supplied the corrected History overlay; M3 verified all 38 previously
  missing paths and reran the canonical History receipt.
- Official comparison and team acceptance remain pending.

## Slide 9 — Demo and fallback

- Show `docs/ml/m3_additional_methods_replay_20261121.md`.
- Show History `readback-01.json` and ItemKNN `rerun-comparison.json`.
- Show `commands.json` for exact Docker commands and exit codes.
- If Docker is unavailable, present persisted receipts and state the limitation.

## Slide 10 — Conclusion

- The four methods are technically comparable on the declared development cohort.
- History + popularity is the strongest observed fixed configuration.
- Final conclusion remains conditional on M1/M2/team review and report freeze.
