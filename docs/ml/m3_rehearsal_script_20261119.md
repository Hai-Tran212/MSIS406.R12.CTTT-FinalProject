# M3 Rehearsal Script — H03 v5 / H04 Evidence

**Target format:** 15 minutes presentation + 5 minutes Q&A
**Owner:** M3
**Status:** Ready for team rehearsal; live rehearsal and timing sign-off remain
team actions.

## 15-minute run of show

| Time | Speaker | Content | Evidence |
|---|---|---|---|
| 0:00–1:00 | M1 | Problem, source window and cohort policy | H02 v5 policy/Silver manifest |
| 1:00–4:00 | M1 | History preservation, deduplication, quarantine and 5V limitations | Silver receipt and M1 acceptance |
| 4:00–5:00 | M2 | Temporal split, labels, candidates and K=10 | Preparation manifest |
| 5:00–8:00 | M2 | ALS/popularity protocol and metric denominators | H03 declaration and comparison manifest |
| 8:00–10:00 | M2 | Main metrics and interpretation | Report results table |
| 10:00–11:00 | M3 | Consumer review and raw-ID/top-K read-back | Owner read-back and review receipt |
| 11:00–13:00 | M3 | H04 independent rerun and exact comparison | `commands.json`, `rerun-comparison.json` |
| 13:00–15:00 | M3 | Limitations, acceptance boundary and conclusion | Report limitations section |

## M3 speaking notes

1. State that the result is a bounded development comparison, not a claim of
   production quality or population-wide performance.
2. Explain that H04 used a fresh source archive at SHA
   `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e` and the received data overlay.
3. Report the verified metrics without rounding away the comparison meaning:
   ALS MAP@10 `0.1124440374`, Recall@10 `0.2446581197`, Coverage@10
   `0.0151948516`; weighted popularity MAP@10 `0.1006308506`, Recall@10
   `0.2478632479`, Coverage@10 `0.0008938148`.
4. Explain that preparation semantics, persisted metrics and ranked item lists
   matched the H03 reference within absolute tolerance `1e-6`; differences are
   empty.
5. Close with the status: M1 data/cohort acceptance is recorded; M2 ML,
   tolerance and ranking acknowledgement remains required before official
   comparison/F05 closure.

## Five-minute Q&A bank

### Why is this not a full-source or production result?

The run uses a declared bounded development cohort and local Docker runtime.
Cloud, full-source scalability, production serving and final-test access were
not exercised.

### Why can ALS have higher MAP but lower Recall than popularity?

MAP rewards earlier placement of relevant items, while Recall measures the
fraction of relevant items retrieved. They use the same frozen denominator but
measure different ranking behaviour.

### How was leakage controlled?

Preparation applies the train-time boundary before aggregation and preserves
the declared development holdout. The H04 read-back checks the resulting counts,
population and persisted predictions.

### What does H04 add beyond the producer run?

M3 executed the preparation and ALS refit from an independent source archive,
then compared the persisted output with the H03 reference using the declared
tolerance and ranking checks.

### What is still pending?

M2 must acknowledge ML/tolerance/ranking semantics, and the team must complete
the actual rehearsal and submission through the official channel.

## Demo fallback

If Docker is unavailable during rehearsal, open these persisted receipts in
order:

1. `artifacts/m3-h03-v5-rerun-20261119-02/commands.json`
2. `artifacts/m3-h03-v5-rerun-20261119-02/owner-readback.json`
3. `artifacts/m3-h03-v5-rerun-20261119-02/rerun-comparison.json`
4. `docs/ml/m3_report_draft_20261119.md`

Read the command exit codes and comparison status directly; do not present a
static screenshot as a live rerun.
