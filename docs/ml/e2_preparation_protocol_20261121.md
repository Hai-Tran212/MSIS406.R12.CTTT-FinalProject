# E2: local preparation task concurrency — frozen protocol

This optional experiment is executed by M2 at the user's request on 21 November
2026. It does not replace M3's independent replay or owner acceptance. The active
combined plan permits a fixed-stage experiment within four staff-hours.

## Question and fixed workload

On one laptop, how does changing local task concurrency from one to two affect
the complete preparation-stage call and Docker command time, with a fixed
partition policy? What fraction of command time lies outside the stage call?

The unchanged pipeline source is `9ed413c5f6fa2120b9a5f8fa0b9d6d2b790a746e`,
archived into a new workspace. Input is the exact H03 H02 v5 development Silver
selection: 60,925 events, 180 selected Parquet files, 6,945,293 bytes. Verify each
selected file and the upstream manifest by SHA-256. Copy the H03 reference receipt
and its five tables without rewriting their identities or absolute container URIs.
The complete original Silver producer inventory also includes a quarantine file;
that file is not part of preparation's selected 180-file workload.

Expected output: 21,331 interactions, 2,697 user mappings, 11,188 item mappings,
78 evaluation users and 78 label rows containing 100 eligible labels. All other
preparation counters must also match H03.

## Execution profile and identity

The exact machine-readable profile is
[`e2_preparation_threads.json`](../../configs/experiments/e2_preparation_threads.json).
Use immutable image
`sha256:d23cb6b5cb0634991f2c076690e7dca0f264062180c1e75f0d1848d2e30cece4`.
Set driver heap to 1g before JVM startup, default parallelism to 4, SQL shuffle
partitions to 4, AQE to false and session timezone to UTC for both arms. Only
the master differs: A=`local[1]`, B=`local[2]`.

This is a deliberate E2 execution profile, not the original H03 default profile.
It does not imply that every stage has four partitions. The thin helper creates
the configured Spark session and calls the original `run_stage` without changing
its logic or internal cache/read-back policy. Record the archived pipeline SHA,
helper commit and file hashes separately. Log actual configuration, JVM maximum
heap, JVM identity, container hostname and software versions in every application.

Keep AC power connected and retain the existing Windows Balanced power scheme.
Record CPU, physical RAM, Docker VM capacity and power state before/after. Do not
close user applications or disable background services. Background load and CPU
temperature are not controlled or continuously measured; disclose this limitation.
Do not set a container CPU quota. Peak RAM is unavailable.

## Order, timers and validity

Run two full untimed preflights, A then B. Each must log the intended runtime and
produce semantically identical outputs to H03. These warmups can warm OS file
cache; they do not warm JIT in subsequent fresh JVMs. Then run exactly
`A B B A B A A B`, serially, in fresh Compose containers/JVMs. Wait 45 seconds
before each measured application, including the first after preflight checks.
Cooldowns are outside command timing and do not guarantee equal CPU temperatures.

Record three nested timers:

- R: existing receipt `duration_seconds`. It ends before late manifest validation
  and publication; it is not the complete preparation-stage duration.
- C: host-independent `perf_counter` immediately around the unchanged `run_stage`
  call, after Spark is ready, including all validation/publication and cleanup
  inside that call.
- W: host `perf_counter` immediately around `subprocess.run` for the full Compose
  command, including container/Python/Spark startup and shutdown.

For each observation retain `W-C` and `(W-C)/W`. Call these the interval/share
outside the stage call, not fixed overhead or Amdahl's serial fraction. The
helper's small setup and logging costs are inside W and outside C.

Each original stage performs its usual checks and read-back. Compare all five
persisted schemas and multisets in both directions against H03 outside the timed
commands: once for preflight, and again for all ten outputs after measurements.
Use `exceptAll`, preserving duplicate multiplicity; Parquet bytes may differ.

Stop on a failed command, identity/count/profile mismatch or semantic mismatch.
Retain all logs and timings. Do not silently replace failures, discard slow valid
observations or resume an existing campaign. Changed helpers/profile/source require
a new campaign; no automatic retries. A summary requires the full registered order
with all eight measured outputs verified.

## Analysis and reproduction

Report all eight measured points and median/minimum/maximum per arm for C and W,
plus the median of the per-observation outside-stage shares. Keep R as a separate
diagnostic in raw evidence. Compute speedups as median(A)/median(B), separately
for C and W. Min/max ranges are not confidence intervals or significance tests.
Interpret descriptively; no worker-node, full-data, scalability, exact serial-cost
or statistically significant superiority claim. Amdahl is qualitative context only.

From the repository root, with Docker ready and the frozen helpers committed:

```powershell
python scripts/run_e2_preparation.py --campaign artifacts/e2-prep-threads-20261121/attempt-01 --prepare-only
python scripts/run_e2_preparation.py --campaign artifacts/e2-prep-threads-20261121/attempt-01
```

The first command saves the preregistration and verifies the copied bytes. The
second verifies committed helper identities, runs the campaign and saves raw
command logs, per-run receipts/runtime records, exact equivalence evidence,
observations CSV/JSON, before/after host records and summary JSON. Use a fresh
campaign directory and a distinct `output_root`/Compose project if reproducing
alongside an existing experiment. Preserve prior H03/H04 artifacts unchanged.
