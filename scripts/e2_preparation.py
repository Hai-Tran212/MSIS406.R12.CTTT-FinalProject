"""Thin E2 adapter: unchanged H03 preparation, explicit timing, exact read-back.

Run only from the archived source workspace with the committed E2 profile.
The profile changes execution settings, never temporal preparation semantics.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
from types import SimpleNamespace
from datetime import datetime, timezone


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def publish(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def identity(path):
    payload = Path(path).read_bytes()
    return {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}


def create_spark(profile, master):
    from pyspark.sql import SparkSession

    if os.environ.get("PYSPARK_SUBMIT_ARGS") != "--driver-memory 1g pyspark-shell":
        raise ValueError("Driver memory must be supplied before JVM startup")
    if os.environ.get("SPARK_MASTER") != master:
        raise ValueError("SPARK_MASTER differs from the requested experiment arm")
    builder = SparkSession.builder.appName("e2-h02-v5-preparation").master(master)
    for key, value in profile["spark_conf"].items():
        builder = builder.config(key, value)
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def actual_runtime(spark, profile, master):
    sc = spark.sparkContext
    management = sc._jvm.java.lang.management.ManagementFactory
    actual = {
        "master": sc.master,
        "default_parallelism": sc.defaultParallelism,
        "spark_conf": {key: spark.conf.get(key) for key in profile["spark_conf"]},
        "driver_memory": sc.getConf().get("spark.driver.memory"),
        "jvm_max_heap_bytes": sc._jvm.java.lang.Runtime.getRuntime().maxMemory(),
        "jvm_name": management.getRuntimeMXBean().getName(),
        "java": sc._jvm.java.lang.System.getProperty("java.version"),
        "spark": spark.version,
        "python": platform.python_version(),
        "hostname": platform.node(),
        "pid": os.getpid(),
    }
    if (
        actual["master"] != master
        or actual["default_parallelism"] != 4
        or actual["spark_conf"] != profile["spark_conf"]
        or actual["driver_memory"] != profile["driver_memory"]
        or actual["jvm_max_heap_bytes"] != profile["driver_heap_bytes"]
    ):
        raise ValueError(f"Runtime differs from preregistered profile: {actual}")
    return actual


def run(args, profile):
    from models.prepare_training_data import run_stage

    baseline = read_json(profile["reference_manifest"])
    upstream = read_json(baseline["input_manifests"][0]["uri"])
    stage_args = SimpleNamespace(
        input=upstream["output_uri"] + "/silver",
        input_manifest=baseline["input_manifests"][0]["uri"],
        output=profile["output_root"] + "/outputs",
        config=profile["preparation_config"],
        run_id=args.run_id,
        attempt_id="01",
        code_sha=profile["source_sha"],
        storage="local",
    )
    record = {
        "run_id": args.run_id,
        "phase": args.phase,
        "arm": args.arm,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "source_sha": profile["source_sha"],
        "profile": identity(args.profile),
        "helper": identity(__file__),
        "status": "failed",
    }
    spark = None
    try:
        master = profile["arms"][args.arm]
        spark = create_spark(profile, master)
        record["runtime"] = actual_runtime(spark, profile, master)
        print(json.dumps({"actual_runtime": record["runtime"]}), flush=True)
        started = time.perf_counter()
        manifest = run_stage(spark, stage_args)
        record["stage_call_s"] = time.perf_counter() - started
        record["receipt_duration_s"] = manifest["duration_seconds"]
        record["manifest"] = manifest["output_uri"] + "/manifest.json"
        record["counts"] = manifest["counts"]
        if record["counts"] != baseline["counts"]:
            raise ValueError("Counts differ from H03; stop the campaign")
        record["status"] = "completed"
    except Exception as exc:
        record["error"] = repr(exc)
        raise
    finally:
        try:
            if spark is not None:
                spark.stop()
        finally:
            publish(args.result, record)


def compare(args, profile):
    from models.prepare_training_data import validate_preparation_manifest
    from pyspark.sql import functions as F

    baseline = read_json(profile["reference_manifest"])
    validate_preparation_manifest(baseline)
    records = [read_json(path) for path in args.records]
    result = {"status": "failed", "reference": identity(profile["reference_manifest"])}
    spark = create_spark(profile, profile["arms"][args.arm])
    try:
        result["runtime"] = actual_runtime(spark, profile, profile["arms"][args.arm])
        reference = {
            name: spark.read.parquet(spec["uri"]).cache()
            for name, spec in baseline["outputs"].items()
        }
        result["runs"] = []
        for record in records:
            manifest = read_json(record["manifest"])
            validate_preparation_manifest(manifest)
            if manifest["counts"] != baseline["counts"]:
                raise ValueError("All preparation counters must match H03")
            for field in ("code_sha", "config", "supporting_configs", "input_sources"):
                if manifest[field] != baseline[field]:
                    raise ValueError(f"Preparation identity differs: {field}")
            checked = {"run_id": record["run_id"], "tables": {}}
            for name, expected in reference.items():
                actual = spark.read.parquet(manifest["outputs"][name]["uri"])
                if actual.schema != expected.schema:
                    raise ValueError(f"Schema mismatch in {name}")
                # exceptAll preserves duplicate multiplicities; both directions.
                checks = actual.exceptAll(expected).select(F.lit("extra").alias("d"))
                checks = checks.unionByName(
                    expected.exceptAll(actual).select(F.lit("missing").alias("d"))
                )
                if checks.limit(1).count():
                    raise ValueError(f"Multiset mismatch in {record['run_id']}/{name}")
                rows = actual.count()
                if rows != baseline["outputs"][name]["rows"]:
                    raise ValueError(f"Row count mismatch in {name}")
                checked["tables"][name] = {"rows": rows, "multiset_equal": True}
            checked["outputs_equivalent"] = True
            result["runs"].append(checked)
        result["status"] = "completed"
    except Exception as exc:
        result["error"] = repr(exc)
        raise
    finally:
        spark.stop()
        publish(args.result, result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("run", "compare"))
    parser.add_argument("--profile", required=True)
    parser.add_argument("--arm", required=True, choices=("A", "B"))
    parser.add_argument("--result", required=True)
    parser.add_argument("--phase", choices=("warmup", "measured"))
    parser.add_argument("--run-id")
    parser.add_argument("--records", nargs="+")
    args = parser.parse_args()
    if args.mode == "run" and (not args.run_id or not args.phase):
        parser.error("run needs --run-id and --phase")
    if args.mode == "compare" and not args.records:
        parser.error("compare needs --records")
    profile = read_json(args.profile)
    try:
        (run if args.mode == "run" else compare)(args, profile)
    except Exception as exc:
        print(f"E2 FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
