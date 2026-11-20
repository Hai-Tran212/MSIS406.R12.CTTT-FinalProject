# H03 extension — M2 History + Popularity on H02 v5, 20 November 2026

M2 completed a fresh fixed-method producer run and separate persisted
prediction/per-user/scalar read-back. The original ALS/popularity artifacts
and preparation are unchanged. M3 independent replay/ACK for the added
method is pending; the original H04 does not cover it.

## Exact execution and input

- Execution source: `959b812c8c51551c9d0dd4928d03e70bb8e7449c`, the M2 merge of
  `7e129a5` and `ee099cb`. Later documentation commits are not execution source.
- Run: `m2-history-popularity-v5-20261120`, stage
  `history_popularity_development`, attempt `01`.
- Preparation manifest SHA-256:
  `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`.
- Original H03 ZIP SHA-256:
  `f69c6fa3cb5c3feadc10bc884ac1e70d8cfb7d2e66ccf5f528aff1a635e48745`.
- Exact config: [history_popularity.yaml](../../configs/history_popularity.yaml).
  Train-only preferences descending/raw product ID ascending; history before
  distinct weighted-popularity fallback; ordinal scores preserve priority.
- All train data: 2,697 users, 21,331 interactions, 11,188 train candidates.
  Generate/evaluate all 78 frozen users and 100 eligible labels, K=10.
- Conservative candidate guard 872,664; bounded fallback expansion 780.
  This method does not perform full user-by-catalog scoring.
- Runtime: Python 3.11.14 / Java 11.0.29 / Spark 3.5.3; UTC, `local[2]`, driver
  setting 1g, shuffle partitions 4. Image:
  `sha256:d23cb6b5cb0634991f2c076690e7dca0f264062180c1e75f0d1848d2e30cece4`.
- Receipt duration 62.039 s; command wall time
  72.844 s; separate read-back command
  51.668 s. These include validation/I/O, not fit-only
  timings. Peak RAM was not measured.

## Results and evidence

| Method | MAP@10 | Recall@10 | Catalog coverage@10 (%) | Missing prediction users |
|---|---:|---:|---:|---:|
| Implicit ALS | 0.112444037 | 0.244658120 | 1.519485 | 0 |
| Weighted popularity | 0.100630851 | 0.247863248 | 0.089381 | 0 |
| Weighted history + popularity | 0.186342593 | 0.341346154 | 3.316053 | 0 |

New method: 31 users with hits, 47 without; 32 recovered label pairs;
371 distinct recommended items. History/fallback supply 460/320 entries
and 24/8 hits. These are descriptive development results on a small warm
population; holdout aggregates informed cohort sizing and were seen in EDA.
The method was added after the original baseline, without a parameter search.

[English manuscript with twelve method/user example rows](three_method_comparison_20261120.md)
and [machine-readable evidence](evidence/history_popularity_v5_20261120.json).
The original [H03](h03_v5_baseline_20261119.md) remains the baseline provenance.

## Verification completed

- Quality, pinned-runtime Spark smoke and the complete integrated suite passed:
  **382 tests**, with two PySpark deprecation warnings. Pytest took 602.56 s;
  the full verification command took 619.127 s on execution source `959b812`.
- Separate owner read-back recomputed scalar and per-user metrics. Analysis
  checked all three persisted methods and twelve method/user example rows.
- A fresh receiver verified 254 source files, 37 new payload files and 484 H03
  payload files. Deliberately altered source/new-output/H03-manifest copies
  were rejected, then restored and verified successfully.
- All 722 original H03 source/payload files and its ZIP checksum remain
  unchanged. The replay wrapper passed syntax/argument-expansion checks with
  Docker stubbed; its constituent CLIs ran on M2. The comparator's same-run
  control is explicitly not an independent M3 replay.

## H04 receive and rerun

Source travels through Git at the execution SHA. The new data-only overlay is
`artifacts/m2-history-popularity-v5-20261120/attempt-01/m2-history-popularity-v5-20261120.zip`;
its SHA-256 sidecar is adjacent. This small ZIP contains only new outputs,
analysis/examples, commands/logs and verification/reproduction helpers. It
does not duplicate monthly raw CSVs, repository source or the 16.7 MB H03 ZIP.

At a fresh source root exported from `959b812`, extract the original H03 ZIP,
then this overlay. Detailed commands and source/payload inventory are in
`artifacts/m2-history-popularity-v5-20261120/HANDOFF.md` and `handoff.json`.
Run `verify_delivery.py` before executing `reproduce.ps1` in a new namespace.
The wrapper runs only the added method, separate read-back and comparison
against M2; it does not refit ALS or prepare Silver again.

Required checks: same source/config/preparation, 78 users/100 labels/11,188
candidates/K=10; exact counts and ordered item lists; scalar absolute tolerance
1e-6; equality of the three persisted tables. Parquet byte equality is not
required across runs. The comparator's same-run control is a checker test,
not M3 independent execution. Do not feed this receipt to the old two-model
reviewer or ALS/serving validators unchanged.

## Owner status and handoff messages

M1 data acceptance is now recorded in the
[M1 acknowledgement](../person1/preparation/reproduction/h04_m1_acknowledgement_20261119.md).
The user previously confirmed sending M2's baseline ACK to M3; the older M1
registry still lacks that confirmation. Synchronize via a new status record,
not by mutating completed manifests. This extension closes the M2 producer
work; M3 replay/ACK and final report integration remain consumer tasks.

**Gửi M1:** M2 đã chạy thật History + Popularity từ source `959b812`, đúng
preparation H03 v5; không rerun ALS/preparation. Metrics/read-back và comparison
analysis đã có. Nhờ ghi nhận M2 producer hoàn thành, đồng bộ ACK baseline mà
người dùng đã gửi M3, và giữ source/input identities cũ. ItemKNN chưa triển khai.

**Gửi M3:** Nhờ chạy riêng phương pháp thứ ba bằng source `959b812` và hai
data overlays H03 + history mới. Dùng `verify_delivery.py`, `reproduce.ps1`
với namespace mới; gửi commands, manifest, read-back, comparator và ACK.
Ghép bản tiếng Anh ba phương pháp; giữ limitations và timing scope. H04 baseline
không thay cho lượt rerun này. Các tin nhắn đã soạn để chuyển, chưa tự gửi.
