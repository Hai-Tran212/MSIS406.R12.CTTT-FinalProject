# M3 H04 Independent Rerun Acknowledgement

**Date:** 2026-11-19 (Asia/Saigon)
**Owner:** M3
**Scope:** H03 v5 consumer review, independent H04 refit, and F05 evidence

## Acknowledgement

M3 received and verified the H03 v5 handoff in
`artifacts/handoffs/handoff-2026118/`. The ZIP SHA-256 matched the supplied
sidecar:

`f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745`

The immutable handoff verification passed for 239 source files and 483 payload
files. The independent run used a fresh Git archive at source SHA
`9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e` and the received data overlay. The
original handoff script was preserved byte-for-byte; its PowerShell path
replacement expression was incompatible with this host, so M3 used a local
wrapper with equivalent commands and `.Replace()` path normalization.

## H04 result

Run output:

`artifacts/m3-h03-v5-rerun-20261119-02/`

All six execution steps returned exit code 0:

1. Handoff/source verification
2. Silver manifest read-back
3. Training-data preparation
4. ALS development refit
5. M2 owner read-back
6. H03 comparison

The rerun produced the expected preparation counts: 60,925 Silver events,
38,140 train events, 22,785 holdout events, 2,697 train users, 21,331 train
interactions, 78 evaluation users, 11,188 candidate items and 872,664 scored
pairs. Persisted prediction read-back passed with 10 items per user, no missing
prediction users, and all per-user metrics matching.

The comparison receipt is
`artifacts/m3-h03-v5-rerun-20261119-02/run_id=m3-h03-v5-rerun-20261119-02/stage=als_development/attempt_id=01/manifest.json`.
It passed with metric absolute tolerance `1e-6`, preparation semantic equality,
and ranked item-list equality. The differences list is empty. Model and
Parquet byte equality were not required by the handoff protocol.

The verified H03 metrics are:

| Model | MAP@10 | Recall@10 | Coverage@10 | Missing users |
|---|---:|---:|---:|---:|
| ALS | 0.1124440374 | 0.2446581197 | 0.0151948516 | 0 |
| Weighted popularity | 0.1006308506 | 0.2478632479 | 0.0008938148 | 0 |

## Acceptance boundary

M1 accepted the H02 v5 data/cohort scope and identified the H02 v5 Silver
manifest as the intended official development comparison input. The M1
acknowledgement is recorded in
`artifacts/handoffs/M1_TO_M3_H04_20261119.md`; M2 ML/tolerance/ranking
acknowledgement remains pending.

M3 acknowledges the H03 package and records H04 as technically passed. The
machine-readable receipts still correctly retain
`consumer_acceptance=pending` and
`independent_actor_and_consumer_acceptance_verified=false`; M1/M2/team
acknowledgement is still required before claiming official comparison or
production/cloud/final-test acceptance.

## Reproduction receipts

- `delivery-verification.json`
- `owner-readback.json`
- `rerun-comparison.json`
- `commands.json`
- preparation manifest under `stage=ml_preparation/attempt_id=01`
- comparison manifest under `stage=als_development/attempt_id=01`
