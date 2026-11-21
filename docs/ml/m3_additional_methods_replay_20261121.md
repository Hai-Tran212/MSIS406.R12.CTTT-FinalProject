# M3 independent replay — History + Popularity and ItemKNN

**Date:** 21 November 2026 (Asia/Saigon)
**Owner:** M3
**Scope:** technical consumer replay of the two additional methods delivered in `handoff-20261121`.

## Result

The History + Popularity replay and the ItemKNN replay completed in the pinned Docker runtime. Persisted outputs were read back and recomputed metrics matched the producer receipts. The ItemKNN seven-table semantic comparison also passed at an absolute tolerance of `1e-6`. After M2 supplied the corrected History overlay, M3 repeated the History replay from the canonical receiver namespace and compared it with the M2 producer receipt.

The M3 branch was fast-forwarded to `origin/main` at `f06ccb2`, which contains
the History + Popularity implementation. ItemKNN is not yet merged into main;
the replay used the exact detached source commit `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c`
from the received M2 handoff.

This closes the M3 technical replay and delivery-integrity work for the new methods. It does not change the team-level `official_comparison` or `consumer_acceptance` flags until M2/M1 complete their owner review.

## Reproduction identities

| Method | Source/code identity | Input | Config | M3 run / attempt |
|---|---|---|---|---|
| History + Popularity | `959b812c8c51551c9d0dd4928d03e70bb8e7449c` | H03 preparation manifest `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`; M2 overlay SHA-256 `56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2` | `configs/history_popularity.yaml` | `m3-history-popularity-v5-rerun-20261121-07` / `01` |
| ItemKNN | `c7a0158b07e7181cf2f1ce2e2f01fc71e2886c4c` | H03 preparation manifest `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd` | `configs/item_knn.yaml` | `m3-itemknn-v5-replay-20261121-04` / `01` |

Both replays used the frozen H03 development population: 78 evaluation users, 100 labels, 11,188 candidate items and `K=10`. No final-test or cloud execution was performed.

## Read-back results

| Method | MAP@10 | Recall@10 | Coverage@10 | Missing users | Read-back |
|---|---:|---:|---:|---:|---|
| History + Popularity | 0.1863425925925926 | 0.34134615384615385 | 0.03316052913836253 | 0 | PASS |
| ItemKNN | 0.03463319088319089 | 0.1111111111111111 | 0.033518055058991775 | 0 | PASS |

History read-back confirms `all_per_user_metrics_match=true` and `model_refitted=false`. ItemKNN read-back confirms `all_per_user_metrics_match=true`, training statistics were recomputed for validation, and predictions were recreated from persisted statistics.

The History comparison receipt reports `differences=[]`, table contents checked for all three persisted tables, metric absolute tolerance `1e-6`, and `same_run_control=false`. The ItemKNN comparison receipt reports `all_seven_tables_semantically_equal=true`, `differences=[]`, metric absolute tolerance `1e-6`, and `same_run_control=false` because this is a new M3 run.

## Delivery integrity resolution

The first receiver of the ItemKNN package verified 484 of 522 declared input files and lacked 38 files from the referenced historical `artifacts/m2-history-popularity-v5-20261120/` overlay. M2 subsequently supplied `m2-history-popularity-v5-20261120.zip` with the exact 38 missing paths. The sidecar SHA-256 matches `56c0397ac0fbe3659ebb7ab03112151d6d9cef1e020f2e873980a60b34b1ccb2`; the package contains 254 source references, 484 H03 references and 37 new payload references, and all 38 previously missing URIs are present.

Accordingly, handoff completeness is **resolved locally** and the corrected History replay is **PASS**. No recovery output was relabelled as the M2 receipt and no producer output was overwritten.

### Prior recovery run

Before the corrected overlay arrived, M3 ran a separate recovery attempt with the
same source, H03 preparation and config. It remains historical evidence only;
the canonical replay is now `m3-history-popularity-v5-rerun-20261121-07`.

## Evidence locations

- History replay manifest, read-back and comparison: `artifacts/m3-history-popularity-v5-rerun-20261121-07/`
- ItemKNN replay manifest, read-back, comparison, delivery verification and commands: `artifacts/m3-itemknn-v5-replay-20261121-04/`
- Corrected History handoff and checksum: `artifacts/handoffs/handoff-20261121/m2-history-popularity-v5-20261120.zip` and its `.sha256` sidecar

## Owner actions

- **M3:** technical replay, persisted read-back, comparison and evidence recording completed.
- **M2:** review and acknowledge the canonical replay receipts, metrics, denominator, tolerance and ranking semantics.
- **M1:** confirm the corrected handoff is readable against the accepted H03/H02 data scope; no data/cohort change is requested.
