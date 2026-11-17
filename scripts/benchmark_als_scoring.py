"""Bounded synthetic scorer comparison; no real input, tuning or final-test access.

One observation per method/case in a shared JVM. Record order and memory
baselines: warm-up/heap retention preclude a controlled speed or RAM claim.
"""

import argparse
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import threading
import time

from pyspark.sql import SparkSession, functions as F

from common.storage import file_reference
from models.als import fit_als, load_als_config, recommend_als
from models.scoring import recommend_als_blockwise


def rss():
    """Sample Linux driver/JVM/tree RSS; shared pages can be counted repeatedly."""
    processes = {}
    for path in Path("/proc").glob("[0-9]*/status"):
        try:
            values = dict(
                line.split(":", 1)
                for line in path.read_text().splitlines()
                if ":" in line
            )
            processes[int(path.parent.name)] = (
                int(values["PPid"]),
                int(values.get("VmRSS", "0 kB").split()[0]) * 1024,
                values["Name"].strip(),
            )
        except (OSError, KeyError, ValueError, ProcessLookupError):
            continue
    selected = {os.getpid()}
    while True:
        expanded = selected | {
            pid for pid, (parent, _, _) in processes.items() if parent in selected
        }
        if expanded == selected:
            break
        selected = expanded
    return {
        "driver_rss_bytes": processes.get(os.getpid(), (0, 0, ""))[1],
        "jvm_rss_bytes": sum(
            size
            for pid, (_, size, name) in processes.items()
            if pid in selected and name == "java"
        ),
        "process_tree_rss_bytes": sum(
            processes[pid][1] for pid in selected if pid in processes
        ),
    }


class MemorySamples:
    def __enter__(self):
        self.baseline = rss()
        self.peak = dict(self.baseline)
        self.stop = threading.Event()

        def sample():
            while not self.stop.wait(0.05):
                for key, value in rss().items():
                    self.peak[key] = max(self.peak[key], value)

        self.thread = threading.Thread(target=sample, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *_):
        for key, value in rss().items():
            self.peak[key] = max(self.peak[key], value)
        self.stop.set()
        self.thread.join()


def task_metrics(events, observations):
    groups, tasks = {}, []
    for path in events.rglob("*"):
        if not path.is_file() or path.name.startswith("."):
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            if event.get("Event") == "SparkListenerJobStart":
                group = (event.get("Properties") or {}).get("spark.jobGroup.id")
                if group:
                    groups.setdefault(group, set()).update(event["Stage IDs"])
            elif event.get("Event") == "SparkListenerTaskEnd":
                tasks.append(event)
    result = {}
    windows = {
        row["group"]: (row["started_epoch_ms"], row["finished_epoch_ms"])
        for row in observations
    }
    for group, stages in groups.items():
        if group not in windows:
            continue
        start, end = windows[group]
        selected = [
            event["Task Metrics"]
            for event in tasks
            if event["Stage ID"] in stages
            and "Task Metrics" in event
            and start <= event["Task Info"]["Launch Time"]
            and event["Task Info"]["Finish Time"] <= end
        ]
        result[group] = {
            "task_count": len(selected),
            "memory_bytes_spilled": sum(
                m.get("Memory Bytes Spilled", 0) for m in selected
            ),
            "disk_bytes_spilled": sum(m.get("Disk Bytes Spilled", 0) for m in selected),
            "max_task_peak_execution_bytes": max(
                (m.get("Peak Execution Memory", 0) for m in selected), default=0
            ),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="new synthetic evidence directory"
    )
    args = parser.parse_args()
    if not Path("/proc/self/status").is_file():
        parser.error("run this resource benchmark in the pinned Linux Docker runtime")
    args.output.mkdir(parents=True, exist_ok=False)
    events = (args.output / "events").resolve()
    events.mkdir()
    sources = [
        "scripts/benchmark_als_scoring.py",
        "src/models/als.py",
        "src/models/scoring.py",
        "src/models/run_als.py",
        "configs/als.yaml",
    ]
    source_refs = [file_reference(path) for path in sources]
    config = load_als_config("configs/als.yaml")
    spark = (
        SparkSession.builder.master(os.environ.get("SPARK_MASTER", "local[2]"))
        .appName("synthetic-als-scoring-benchmark")
        .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "1g"))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        .config("spark.eventLog.enabled", "true")
        .config("spark.eventLog.compress", "false")
        .config("spark.eventLog.dir", events.as_uri())
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    runtime = {"spark": spark.version, "master": spark.sparkContext.master}
    observations = []
    try:
        for user_count, item_count in ((32, 64), (512, 512)):
            users = (
                spark.range(user_count)
                .select(F.col("id").cast("int").alias("user_idx"))
                .cache()
            )
            catalog = (
                spark.range(item_count)
                .select(
                    (F.col("id") + 9000000000).alias("product_id"),
                    F.col("id").cast("int").alias("item_idx"),
                )
                .cache()
            )
            train = (
                users.withColumn(
                    "offset", F.explode(F.array(*[F.lit(i) for i in range(4)]))
                )
                .select(
                    "user_idx",
                    ((F.col("user_idx") * 4 + F.col("offset")) % item_count)
                    .cast("int")
                    .alias("item_idx"),
                    F.lit(1.0).alias("preference"),
                )
                .cache()
            )
            model = fit_als(train, catalog, config)
            factors = [model.userFactors.cache(), model.itemFactors.cache()]
            for frame in factors:
                frame.count()
            # Same small dot-product warm-up before either measured method.
            model.transform(users.limit(2).crossJoin(catalog.limit(4))).agg(
                F.sum("prediction")
            ).collect()
            digests = []
            try:
                for method in ("reference", "blockwise"):
                    group = f"{user_count}x{item_count}-{method}"
                    spark.sparkContext.setJobGroup(group, group)
                    started_epoch_ms = time.time_ns() // 1000000
                    started = time.monotonic()
                    with MemorySamples() as memory:
                        if method == "reference":
                            predictions, diagnostics = recommend_als(
                                model,
                                users,
                                catalog,
                                10,
                                config["limits"]["max_scoring_pairs"],
                            )
                            manager = nullcontext(
                                (
                                    predictions,
                                    diagnostics,
                                    {
                                        "strategy": "cartesian_reference",
                                        "blocks_scored": 1,
                                        "max_block_pairs": user_count * item_count,
                                    },
                                )
                            )
                        else:
                            manager = recommend_als_blockwise(
                                model,
                                users,
                                catalog,
                                10,
                                config["limits"]["max_scoring_pairs"],
                                user_block_size=config["scoring"]["user_block_size"],
                                item_block_size=config["scoring"]["item_block_size"],
                            )
                        with manager as (predictions, diagnostics, stats):
                            digest = hashlib.sha256()
                            count = 0
                            for row in predictions.orderBy(
                                "user_idx"
                            ).toLocalIterator():
                                digest.update(
                                    json.dumps(
                                        row.asDict(recursive=True),
                                        sort_keys=True,
                                        allow_nan=False,
                                    ).encode()
                                )
                                count += 1
                            assert count == user_count
                    digests.append(digest.hexdigest())
                    observations.append(
                        {
                            "group": group,
                            "users": user_count,
                            "items": item_count,
                            "pairs": user_count * item_count,
                            "method": method,
                            "duration_seconds": time.monotonic() - started,
                            "started_epoch_ms": started_epoch_ms,
                            "finished_epoch_ms": time.time_ns() // 1000000,
                            "memory_baseline": memory.baseline,
                            "memory_peak": memory.peak,
                            "diagnostics": diagnostics,
                            "scoring": stats,
                            "output_sha256": digest.hexdigest(),
                        }
                    )
                    spark.sparkContext.setLocalProperty("spark.jobGroup.id", None)
                assert (
                    len(set(digests)) == 1
                ), "blockwise and reference ranking/scores differ"
            finally:
                for frame in (*factors, train, catalog, users):
                    frame.unpersist(blocking=True)
    finally:
        spark.stop()
    metrics = task_metrics(events, observations)
    for observation in observations:
        observation["task_metrics"] = metrics[observation["group"]]
    if source_refs != [file_reference(path) for path in sources]:
        raise ValueError("benchmark source/config changed during execution")
    report = {
        "kind": "synthetic_scoring_comparison_not_scale_acceptance",
        "status": "PASS",
        "method_order": ["reference", "blockwise"],
        "observations_per_method_case": 1,
        "shared_jvm": True,
        "rss_sampling_seconds": 0.05,
        "rss_caveat": (
            "Process-tree RSS counts shared pages repeatedly; "
            "heap/JIT/order can affect observations"
        ),
        "final_test_data_read": False,
        "real_data_read": False,
        "sources": source_refs,
        "runtime": runtime,
        "observations": observations,
    }
    with (args.output / "benchmark.json").open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2)
        target.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
