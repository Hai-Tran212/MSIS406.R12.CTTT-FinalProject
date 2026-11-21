# M3 independent replay — History + Popularity and ItemKNN

**Date:** 21 November 2026 (Asia/Saigon)
**Owner:** M3
**Scope:** technical consumer replay of the two additional methods delivered in `handoff-20261121`.

## Result

The History + Popularity replay and the ItemKNN replay completed in the pinned Docker runtime. Persisted outputs were read back and recomputed metrics matched the producer receipts. The ItemKNN seven-table semantic comparison also passed at an absolute tolerance of `1e-6`.

The M3 branch was fast-forwarded to `origin/main` at `f06ccb2`, which contains
the History + Popularity implementation. ItemKNN is not yet merged into main;
the replay used the exact detached source commit `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c`
from the received M2 handoff.

This closes the M3 technical replay work for the new methods. It does not change the team-level `official_comparison` or `consumer_acceptance` flags until M2/M1 complete their owner review.

## Reproduction identities

| Method | Source/code identity | Input | Config | M3 run / attempt |
|---|---|---|---|---|
| History + Popularity | `959b812c8c51551c9d0dd4928d03e70bb8e7449c` | H03 preparation manifest `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd` | `configs/history_popularity.yaml` | `m3-history-popularity-v5-replay-20261121-01` / `01` |
| ItemKNN | `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c` | H03 preparation manifest `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd` | `configs/item_knn.yaml` | `m3-itemknn-v5-replay-20261121-04` / `01` |

Both replays used the frozen H03 development population: 78 evaluation users, 100 labels, 11,188 candidate items and `K=10`. No final-test or cloud execution was performed.

## Read-back results

| Method | MAP@10 | Recall@10 | Coverage@10 | Missing users | Read-back |
|---|---:|---:|---:|---:|---|
| History + Popularity | 0.1863425925925926 | 0.34134615384615385 | 0.03316052913836253 | 0 | PASS |
| ItemKNN | 0.03463319088319089 | 0.1111111111111111 | 0.033518055058991775 | 0 | PASS |

History read-back confirms `all_per_user_metrics_match=true` and `model_refitted=false`. ItemKNN read-back confirms `all_per_user_metrics_match=true`, training statistics were recomputed for validation, and predictions were recreated from persisted statistics.

The ItemKNN comparison receipt reports `all_seven_tables_semantically_equal=true`, `differences=[]`, metric absolute tolerance `1e-6`, and `same_run_control=false` because this is a new M3 run.

## Delivery integrity limitation

The ItemKNN delivery manifest listed 522 input files. The received handoff verified 484 and lacked 38 files, all from the referenced historical `artifacts/m2-history-popularity-v5-20261120/` overlay. The missing files are producer-side History analysis/receipt artifacts; the H03 preparation input, ItemKNN source/config/payload and all files required for the M3 producer/read-back/comparison were present.

Accordingly, the technical replay is **PASS**, while handoff completeness remains **changes_requested / pending consumer review** for M2/M1. No missing artifact was fabricated and no producer output was overwritten.

### Recovery run

Because the original 38 files were absent from the workspace, M3 ran a separate
History + Popularity recovery attempt with the same source, H03 preparation and
config. It passed read-back with the same metrics and zero missing users. This
recovers a usable technical input/output for local analysis, but it does not
restore the original M2 files or their declared hashes. The recovery record is
`artifacts/m3-history-popularity-v5-input-recovery-20261121-01/recovery-note.json`.

## Evidence locations

- History replay manifest, read-back and commands: `artifacts/m3-history-popularity-v5-replay-20261121-01/`
- ItemKNN replay manifest, read-back, comparison, delivery verification and commands: `artifacts/m3-itemknn-v5-replay-20261121-04/`
- Received handoff: `artifacts/handoffs/handoff-20261121/`

## Owner actions

- **M3:** technical replay, persisted read-back, comparison and evidence recording completed.
- **M2:** review the replay receipts and either acknowledge the results or resend the 38 missing historical overlay files.
- **M1:** confirm handoff completeness/readability after the M2 response; no data/cohort change is requested.
