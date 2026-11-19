# M3 Presentation Outline — H03 v5 Recommendation Evaluation

This outline uses only verified local evidence. Replace “technical baseline”
with “official result” only after M1/M2/team acceptance is recorded.

## Slide 1 — Problem and M3 responsibility

- Compare ALS with weighted popularity under one frozen evaluation protocol.
- M3 validates consumer-facing evidence, metrics, reproducibility and limits.
- Deliverable: a traceable result, not a production-quality claim.

## Slide 2 — Data scope

- Window: 2019-10-01 to 2019-11-15.
- Silver: 60,925 events; 58 duplicates removed; zero quarantined.
- Development comparison: 78 evaluation users, 100 eligible pairs,
  11,188 candidate items.
- State explicitly that this is a bounded development cohort.

## Slide 3 — Evaluation design

- Same labels, candidates, K=10 and frozen user denominator for both models.
- 872,664 scoring pairs; missing users contribute zero.
- Train: 2,697 users and 21,331 weighted interactions.
- Cold/excluded counts remain visible in the preparation receipt.

## Slide 4 — Reproducibility path

- H03 ZIP and sidecar checksum verified.
- Fresh Git archive source SHA:
  `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`.
- Docker: Python 3.11.14, Spark 3.5.3, `local[2]`.
- Six successful steps: verify, Silver read-back, preparation, refit, owner
  read-back, H03 comparison.

## Slide 5 — Main metrics

| Model | MAP@10 | Recall@10 | Coverage@10 |
|---|---:|---:|---:|
| ALS | 0.112444 | 0.244658 | 0.015195 |
| Weighted popularity | 0.100631 | 0.247863 | 0.000894 |

Speaker point: ALS leads MAP and coverage; popularity has a small Recall lead.

## Slide 6 — What H04 proves

- Preparation semantics match the H03 reference.
- Persisted scalar and per-user metrics match.
- Ordered ranked item lists match.
- Absolute metric tolerance: `1e-6`; differences: empty.
- Byte-identical model/Parquet files are not required by the protocol.

## Slide 7 — Interpretation

- ALS provides the stronger ranking score on this cohort.
- Popularity remains a useful low-complexity baseline and has higher Recall in
  this comparison.
- Coverage shows the practical diversity difference between the models.
- Avoid causal or population-wide claims.

## Slide 8 — Limitations and status

- No cloud, Firestore, BigQuery, production-serving or final-test acceptance.
- Bounded cohort; no general representativeness claim.
- Official comparison and team acceptance remain pending.
- H04 technical evidence and M3 acknowledgement are complete.

## Slide 9 — Demo and fallback

- Open `artifacts/m3-h03-v5-rerun-20261119-02/commands.json` to show the exact
  commands and exit codes.
- Open `rerun-comparison.json` to show `status=passed` and an empty differences
  list.
- Open the comparison manifest to show run ID, attempt ID, source SHA, frozen
  population and metrics.
- If live Docker is unavailable, present these persisted receipts and state the
  limitation explicitly.
