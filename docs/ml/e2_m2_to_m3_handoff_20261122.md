# M2 → M3: completed E2 preparation experiment

**Date:** 22 November 2026 (UTC+7)

**Owner:** M2; **consumer:** M3 report/slides

**Delivery:** Git branch `m2/m02-evaluation-contract`

**Status:** producer measurements and validation complete; report integration requested

## Files to use

| Purpose | Repository file |
|---|---|
| English methods, results, limitations and reproduction | [E2 results](e2_preparation_results_20261122.md) |
| Fixed question, controls, order, timers and failure rules | [Frozen protocol](e2_preparation_protocol_20261121.md) |
| Ten run records, actual runtime settings, exact equivalence and independent audit | [Evidence JSON](evidence/e2_preparation_threads_20261122.json) |
| Figure for insertion | [PNG](figures/e2_preparation_threads_20261122.png) |
| Editable vector figure | [SVG](figures/e2_preparation_threads_20261122.svg) |
| Portable file identities and delivery scope | [Handoff inventory](evidence/e2_handoff_20261122.json) |

All files are available through Git. Raw Parquet, command logs, snapshots and
backup files remain in ignored local artifacts. There is no new dataset/model ZIP.
M3 can integrate the published evidence without retraining models or rerunning E2.

## Ready-to-use results table

Times are seconds; each cell is median (minimum–maximum). Warmups are excluded.

| Setting | Measured n | Complete preparation-stage call C | Full Docker command W | Median per-run outside-stage share |
|---|---:|---:|---:|---:|
| `local[1]` | 4 | 64.85 (63.79–66.30) | 69.64 (68.75–70.98) | 6.88% |
| `local[2]` | 4 | 44.85 (44.54–44.95) | 49.75 (49.47–50.00) | 9.97% |

**Suggested report paragraph:**

> On the fixed H02 v5 preparation workload (60,925 events in 180 Parquet files,
> 6.95 MB), increasing local task concurrency from one to two reduced the median
> complete stage-call time from 64.85 s to 44.85 s (1.446× observed speedup,
> 30.85% lower elapsed time). Full Docker command time decreased from 69.64 s to
> 49.75 s (1.400×). Both settings used default parallelism 4, SQL shuffle
> partitions 4, AQE disabled, UTC and a 1 GiB driver heap. Four fresh-JVM runs per
> setting followed a balanced fixed order after two excluded preflights. All five
> output tables from every execution matched H03 exactly. These descriptive
> results apply to one laptop and one small workload; Balanced power mode,
> uncontrolled background load and unmeasured temperature limit generalization.

**Suggested figure caption:** Individual elapsed times for fixed-workload local
preparation with one or two task threads. Numbers identify execution order;
horizontal lines show medians, not confidence intervals. Two preflights are excluded.

## Interpretation boundaries

- C covers the complete unchanged `run_stage` call after Spark is ready. The
  historical receipt timer R ends earlier; it is not the complete stage duration.
- W covers the full Compose command. `(W−C)/W` is the time share outside the stage
  call, not fixed startup overhead or Amdahl's serial fraction. The data do not
  support a claim that outside-stage overhead dominates.
- The E2 profile deliberately fixes AQE/default parallelism; it is not the
  original H03 default profile. Not every physical stage has four partitions.
- Report the observed 1.446×/1.400× ratios with their timer scopes. No statistical
  significance, multi-node scalability, full-data performance or peak-RAM claim.
- Keep the four recommendation-method quality results and their frozen protocol
  unchanged. E2 measures preparation, not comparative model training speed.

## Provenance and receipt checks

- Pipeline source: `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`.
- Executed measurement helpers: `ca0d2a02c569d4746b6e272c070dd866a4064538`.
- H03 preparation manifest: `a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`.
- Silver manifest: `db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1`.
- Runtime image: `sha256:d23cb6b5cb0634991f2c076690e7dca0f264062180c1e75f0d1848d2e30cece4`.
- Two preflights plus eight measured runs in order `A B B A B A A B`, with 45 s
  before each measured command; all ten runs validated, with 50 output tables
  matching H03. Seven focused control tests passed.
- Expected preparation: 21,331 interactions, 2,697 train users, 11,188 candidates,
  78 evaluation users and 100 eligible labels.

## M3 next actions and separate owner gates

1. Add a short E2 subsection/table to the existing report and a figure or backup
   slide using the files above; cite the evidence JSON and fixed profile.
2. Check that report/slides use the same medians, timer scopes and limitations.
3. Reply `received` / `changes_requested` for this E2 documentation handoff,
   identifying any concrete number, figure or provenance issue.

This publication integrates `origin/main` at
`7d6f98bb71f40d972f10862c5e6d9fa1d1a6e2e4` into M2 without changing model code.
It does not issue an ACK for History or ItemKNN, change `official_comparison` or
`consumer_acceptance`, or close M2-06/F05/H05 on behalf of the team. Review of
History canonical run `m3-history-popularity-v5-rerun-20261121-07`, attempt `01`,
still needs its exact receipts. Keep that request separate from E2 integration.

**Update — 23 November 2026:** the canonical History receipts have now been
received and M2 accepted History 07/01 and ItemKNN 04/01 in the separate
[M2-06 owner ACK](evidence/m2_added_methods_acknowledgement_20261123.md).
The paragraph above records the boundary at E2 publication on 22 November;
its missing-receipt request is resolved by that new ACK. E2 report integration
and remaining owner/team closure are still separate actions.

**Report update — 24 November 2026:** E2 is now integrated into the
[M3 report draft](m3_report_draft_20261119.md) and current
[M2 manuscript](four_method_comparison_20261120.md), with a completed
[ML narrative review](report_review_20261124.md). M3 should synchronize the final
slides/captions and confirm the combined report; the original E2 evidence and
figure bytes are unchanged.

## Message for M3

M2 đã push E2 và tích hợp main mới nhất trên nhánh `m2/m02-evaluation-contract`.
Bạn dùng file handoff này để lấy phần viết tiếng Anh, evidence JSON và PNG/SVG
cho report/slides. Median stage-call: 64,85 → 44,85 giây (1,446×); command wall:
69,64 → 49,75 giây (1,400×), bốn lượt mỗi cấu hình; 50/50 bảng output khớp H03.
Giữ rõ phạm vi preparation trên một laptop, Balanced mode/background-load
limitations; tỷ lệ ngoài stage không phải overhead cố định. Nhờ phản hồi received
hoặc changes_requested cho gói E2. ACK History canonical 07 và các gate ML vẫn
được xử lý riêng khi đủ receipts.
