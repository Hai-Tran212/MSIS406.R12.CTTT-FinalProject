# E2: local task concurrency on fixed H02 v5 preparation

**Result:** increasing local task concurrency from one to two reduced the observed
median complete preparation-stage time from **64.85 s to 44.85 s** (1.446× speedup,
30.85% lower elapsed time). The median full Docker command time fell from
**69.64 s to 49.75 s** (1.400×, 28.56% lower). These are descriptive measurements
of one small, fixed workload on one laptop, not multi-node scalability evidence.

All ten preparation executions, including two excluded preflights, passed the
original stage's validation and independent post-run schema/multiset comparison
of all five persisted tables against H03. No measured observation was replaced.

## Methods and provenance

The question, settings, ordering, timer scopes, failure rules and interpretation
were frozen in the [protocol](e2_preparation_protocol_20261121.md) and
[profile](../../configs/experiments/e2_preparation_threads.json) before measuring.
The underlying pipeline source was archived from
`9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`. The executed measurement adapter and
host runner were committed at
`ca0d2a02c569d4746b6e272c070dd866a4064538`; their exact file hashes and the
preregistration identity are retained in the [evidence JSON](evidence/e2_preparation_threads_20261122.json).
The producer source and helper identities are deliberately separate.

The input comprised 60,925 development Silver events in 180 selected Parquet files
(6,945,293 bytes), verified against the original H03 inventory. The upstream
Silver manifest SHA-256 was
`db824408546b3c4b8d9cf2bc45b7ef17c0eaa524292c0876e32e4e39f91ad4a1`.
The H03 preparation reference manifest SHA-256 was
`a49cf4560fa80e207584fbca9ba88f3e6e395253395e3a1b6df48d1a97c76fdd`.
No final-test partition was read, and no model was trained or tuned.

| Fixed resource or setting | Recorded value |
|---|---|
| CPU | Intel Core i5-1335U; 10 cores / 12 logical processors |
| Host | Windows 10 Pro; 16,845,541,376 bytes physical RAM |
| Power | AC-connected status before/after; existing Balanced scheme retained |
| Docker VM capacity | 12 CPUs; 8,162,918,400 bytes RAM; no container CPU quota |
| Runtime | Spark 3.5.3; Python 3.11.14; Java 11.0.29 |
| Immutable image | `sha256:d23cb6b5cb0634991f2c076690e7dca0f264062180c1e75f0d1848d2e30cece4` |
| Driver maximum heap | 1,073,741,824 bytes (1 GiB), verified from each JVM |
| Default parallelism / SQL shuffle partitions | 4 / 4 |
| Adaptive query execution / session timezone | Disabled / UTC |
| Changing variable | A=`local[1]`, B=`local[2]` |

The fixed E2 execution profile differs from H03's original defaults. It preserves
the preparation computation and outputs, but does not force every physical stage
to have four partitions. Each application recorded its actual configuration and
used a fresh Compose container and JVM; ten distinct container hostnames were
observed. Internal preparation persistence remained unchanged. OS file caches
were permitted and not flushed; preflight did not warm JIT in later fresh JVMs.

Two excluded preflights, A then B, passed exact equivalence before measurement.
The eight measured runs followed `A B B A B A A B`, with 45 seconds before each
measured run. Cooldowns were outside command timers. The measured commands ran
on **22 November 2026, approximately 00:00:39–00:13:52 UTC+7**; the namespace
retains the 21 November creation date. The campaign, from the first preflight
through final host-state recording, took approximately **19 minutes 40 seconds**,
including six minutes of cooldowns and external equivalence checks.

## Results

Times below are seconds. R is the existing receipt interval; C is the **entire
unchanged `run_stage` call after Spark is ready**, including late validation and
manifest publication; W is the full Compose command measured on the host. The
original receipt ends before some validation/publication and must not be labelled
the complete stage duration.

| Setting | Measured n | C: median (min–max) | W: median (min–max) | Median per-run `(W−C)/W` |
|---|---:|---:|---:|---:|
| `local[1]` | 4 | 64.85 (63.79–66.30) | 69.64 (68.75–70.98) | 6.88% |
| `local[2]` | 4 | 44.85 (44.54–44.95) | 49.75 (49.47–50.00) | 9.97% |

The ratio of medians A/B was **1.446** for C and **1.400** for W. The percentage
reductions use `1 − median(B)/median(A)`. The outside-stage share is the median of
individual shares, not a ratio derived from group medians.

| Execution order | Setting | R | C | W | Outside-stage share |
|---:|---|---:|---:|---:|---:|
| 1 | `local[1]` | 56.217 | 66.298 | 70.981 | 6.60% |
| 2 | `local[2]` | 34.972 | 44.947 | 49.927 | 9.98% |
| 3 | `local[2]` | 35.079 | 44.922 | 50.004 | 10.16% |
| 4 | `local[1]` | 54.142 | 64.542 | 69.367 | 6.96% |
| 5 | `local[2]` | 34.657 | 44.772 | 49.576 | 9.69% |
| 6 | `local[1]` | 53.721 | 63.786 | 68.749 | 7.22% |
| 7 | `local[1]` | 54.512 | 65.167 | 69.921 | 6.80% |
| 8 | `local[2]` | 34.401 | 44.536 | 49.469 | 9.97% |

![All measured stage-call and command times, with execution order and medians](figures/e2_preparation_threads_20261122.png)

The [SVG figure](figures/e2_preparation_threads_20261122.svg) is available for
report/slide export. Points are individual observations; horizontal lines are
medians, not confidence intervals. Warmups are excluded.

## Interpretation and limitations

Two local task threads were faster in every measured observation in this fixed
profile. The data support the practical observation that preparation benefited
from higher local concurrency on this laptop. Four repetitions per setting and
one workload do not establish statistical significance, performance equivalence,
or an expected speedup on other machines or datasets. Range overlap/non-overlap
is not used as a statistical test.

Time outside the complete stage call was approximately five seconds per measured
command and accounted for 6.88%/9.97% of command time at the group median of
per-run shares. This does **not** support an outside-stage-overhead-dominates
interpretation. It also does not measure all overhead inside preparation or an
Amdahl serial fraction. The roughly ten-second difference between R and C
includes late validation/publication and cleanup excluded by the receipt timer;
using `W−R` as startup overhead would misclassify that work.

Amdahl's law offers qualitative context for sub-linear improvement, but the
experiment did not instrument individual cost components. Hashing, metadata
operations, global mapping windows, distributed validation, writes and scheduling
may contribute differently. Their individual costs or causal effects cannot be
separated by these two configurations.

Background applications were not closed and CPU temperature/frequency were not
continuously measured. WMI CPU-load snapshots were 59% before the first preflight
and 18% after final verification; these are not measurements of load during each
timed run. Balanced power mode was retained. Balanced ordinal order and fixed
cooldowns reduce some ordering concerns but do not ensure identical thermal,
scheduler or background-load conditions. Cache state was not guaranteed identical.
The workload is small and fragmented into 180 files; results cannot establish
full-data performance, multi-node scalability or file-layout effects. Peak RAM is
**unavailable**; configured driver heap and VM capacity are not peak-memory data.

## Validation, artifacts and reproduction

The post-campaign audit independently recomputed summary values from raw command
and application records, checked timer nesting, verified all 239 archived source
files unchanged, and rechecked all 199 copied references in both the original H03
workspace and experiment snapshot. All ten outputs passed schema and bidirectional
`exceptAll` comparison for all five tables (50 unique output tables):

- 21,331 training interactions;
- 2,697 user and 11,188 item mappings;
- 78 evaluation users;
- 78 label rows containing 100 eligible labels;
- all remaining preparation counters identical to H03.

Seven focused control tests passed; formatting/lint checks passed for the E2
scripts. Existing model source/config/results and original H03/H04 artifacts were
preserved. Setup attempt 01 failed while collecting Windows metadata, before any
Spark run or timing observation. The host helper was fixed and committed before
creating attempt 02; all eight registered measurements succeeded without retries.

Local raw evidence is retained under
`artifacts/e2-prep-threads-20261121/attempt-02/`: `preregistration.json`,
`execution_identity.json`, `observations.json`, `observations.csv`, `summary.json`,
`host_after.json`, command logs, frozen workspace and the comparison receipts.
`observations.jsonl` is a provisional append-only journal; its pre-verification
validity flags are superseded by final JSON/CSV and comparison receipts.
Large generated outputs remain ignored. The committed evidence JSON contains
per-run runtime/timer records, equivalence results and the independent audit;
no additional data ZIP is required to read or integrate the results.

For a new sequential reproduction with the original H03 workspace available,
use a fresh campaign directory, for example:

```powershell
python scripts/run_e2_preparation.py --campaign artifacts/e2-prep-threads-20261121/attempt-03 --prepare-only
python scripts/run_e2_preparation.py --campaign artifacts/e2-prep-threads-20261121/attempt-03
python scripts/plot_e2_preparation.py docs/ml/evidence/e2_preparation_threads_20261122.json docs/ml/figures/e2_preparation_threads_20261122
```

Do not run campaigns concurrently or overwrite published output identities.
New independent receiver experiments should freeze their own distinct namespace
and identities. The figure command renders the published evidence; it does not
run Spark or change the measurements.

## M3 integration

This English section, figure and compact evidence are ready for the experiments
and limitations sections. Use C/W speedups with their explicit scopes and retain
the single-laptop/background-load limitations. These are M2 producer measurements;
they do not substitute for M3's independent replay/ACK of History and ItemKNN or
close the separate M2-06/F05/H05 owner-review gates. No model rerun or new cohort is
needed to integrate this E2 evidence into the report.
