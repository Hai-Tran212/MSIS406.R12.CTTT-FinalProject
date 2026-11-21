# M3 Rehearsal Script — Four-Method Recommendation Evidence

**Target format:** 15 minutes presentation + 5 minutes Q&A
**Owner:** M3
**Status:** Script and demo fallback ready; live rehearsal and timing sign-off
remain team actions.

## 15-minute run of show

| Time | Speaker | Content | Evidence |
|---|---|---|---|
| 0:00–1:00 | M1 | Problem, source window and cohort policy | H02 v5 policy/Silver manifest |
| 1:00–4:00 | M1 | History preservation, deduplication, quarantine and limitations | Silver receipt/M1 acceptance |
| 4:00–5:00 | M2 | Temporal split, labels, candidates and K=10 | Preparation manifest |
| 5:00–7:00 | M2 | Four methods and fixed configurations | H03/four-method analysis |
| 7:00–9:00 | M2 | Metrics and interpretation | Four-method results table |
| 9:00–11:00 | M3 | Independent replay and persisted read-back | Replay report/read-back receipts |
| 11:00–13:00 | M3 | H04 comparison, delivery gap and recovery boundary | Commands/comparison/recovery note |
| 13:00–15:00 | M3 | Limitations, acceptance boundary and conclusion | Report limitations section |

## M3 speaking notes

1. State that this is a bounded development comparison, not a production,
   population-wide, cloud-scale or final-test claim.
2. Explain that all methods share the same 78-user population, 100 eligible
   labels, 11,188 candidates, denominator and `K=10`.
3. Report the four metrics: popularity MAP/Recall/coverage `0.100631 /
   0.247863 / 0.0894%`; History + popularity `0.186343 / 0.341346 / 3.3161%`;
   ItemKNN `0.034633 / 0.111111 / 3.3518%`; ALS `0.112444 / 0.244658 / 1.5195%`.
4. Explain that M3 independently replayed History and ItemKNN. Read-back passed,
   and ItemKNN's seven semantic tables matched within `1e-6`.
5. State the boundary accurately: the ItemKNN handoff lacks 38 historical
   overlay files; M3 created a separate recovery run, but did not relabel it as
   the original M2 receipt.
6. Close with the status: technical evidence is PASS; M2/M1/team acceptance,
   live rehearsal and official submission remain pending.

## Five-minute Q&A bank

### Why is this not a full-source or production result?

The run uses a declared bounded development cohort and local Docker runtime.
Cloud, full-source scalability, production serving and final-test access were
not exercised.

### Why can ALS have higher MAP but lower Recall than popularity?

MAP rewards earlier placement of relevant items, while Recall measures the
fraction of relevant items retrieved. They use the same frozen denominator but
measure different ranking behaviour.

### Why does ItemKNN have high coverage but low quality metrics here?

Coverage counts distinct catalog items, while MAP/Recall measure eligible label
recovery. This fixed LSO binary ItemKNN configuration covered 375 items but
recovered 11 labels, compared with History's 371 items and 32 labels.

### How was leakage controlled?

Preparation applies the train-time boundary before aggregation and preserves the
declared holdout. The replay read-back checks counts, population and persisted
predictions.

### What is still pending?

M2 must acknowledge ML/tolerance/ranking semantics, M1/M2 must resolve or
account for the 38-file delivery gap, and the team must complete rehearsal and
submission through the official channel.

## Demo fallback

If Docker is unavailable during rehearsal, open these persisted receipts in order:

1. `docs/ml/m3_report_draft_20261119.md`
2. `artifacts/m3-history-popularity-v5-replay-20261121-01/readback-01.json`
3. `artifacts/m3-itemknn-v5-replay-20261121-04/owner-readback.json`
4. `artifacts/m3-itemknn-v5-replay-20261121-04/rerun-comparison.json`
5. `artifacts/m3-history-popularity-v5-input-recovery-20261121-01/recovery-note.json`

Read command exit codes and comparison status directly; do not present a static
screenshot as a live rerun.
