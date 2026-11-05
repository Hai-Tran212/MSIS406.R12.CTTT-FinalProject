"""Build a bounded raw ETL smoke sample or a history-preserving Silver ML sample."""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from itertools import islice
from pathlib import Path
import sys
import time

from pyspark.sql import functions as F
import yaml

from common.manifest import validate_manifest
from common.spark import create_stage_spark
from common.storage import (
    attempt_path,
    file_reference,
    output_references,
    read_json,
    reserve_attempt,
    write_json,
)
from ingestion.profile_input import RAW_COLUMNS


def select_user_history(events, settings):
    modulo = settings["modulo"]
    buckets = settings["selected_buckets"]
    if (
        type(modulo) is not int
        or modulo < 1
        or not buckets
        or any(type(value) is not int or not 0 <= value < modulo for value in buckets)
        or len(set(buckets)) != len(buckets)
    ):
        raise ValueError("invalid modulo/selected_buckets")
    start = datetime.strptime(settings["study_start"], "%Y-%m-%d")
    end = datetime.strptime(settings["study_end_exclusive"], "%Y-%m-%d")
    if start >= end:
        raise ValueError("study_start must precede study_end_exclusive")
    in_window = events.filter(
        (F.col("event_time") >= F.lit(start)) & (F.col("event_time") < F.lit(end))
    )
    return in_window.filter(
        F.pmod(F.xxhash64(F.col("user_id").cast("string")), F.lit(modulo)).isin(buckets)
    )


def build_etl(args, settings, output):
    limit = settings["etl"]["max_records_per_file"]
    if type(limit) is not int or limit < 1:
        raise ValueError("max_records_per_file must be positive")
    if str(output).startswith("gs://"):
        raise ValueError("ETL extraction runs locally before immutable upload")
    months, dates, events = Counter(), Counter(), Counter()
    sources, outputs = [], []
    count = 0
    for index, path in enumerate(map(Path, args.input)):
        before = path.stat()
        target = Path(output) / f"source-{index:02d}.csv"
        sample_count = 0
        with path.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            if next(reader, None) != RAW_COLUMNS:
                raise ValueError(f"unexpected header: {path}")
            with target.open("x", encoding="utf-8", newline="") as destination:
                writer = csv.writer(destination)
                writer.writerow(RAW_COLUMNS)
                for row in islice(reader, limit):
                    writer.writerow(row)
                    sample_count += 1
                    if len(row) == 9:
                        events[row[1]] += 1
                        try:
                            date = datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S UTC")
                            months[date.strftime("%Y-%m")] += 1
                            dates[date.date().isoformat()] += 1
                        except ValueError:
                            pass  # Raw ETL sample retains invalid values for Silver.
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError(f"source changed during sampling: {path}")
        with target.open(encoding="utf-8", newline="") as source:
            reader = csv.reader(source, strict=True)
            if next(reader) != RAW_COLUMNS or sum(1 for _ in reader) != sample_count:
                raise ValueError("ETL sample read-back mismatch")
        count += sample_count
        sources.append(
            {
                "uri": path.as_posix(),
                "bytes": before.st_size,
                "mtime_ns": before.st_mtime_ns,
                "records_selected": sample_count,
                "checksum_scope": "source_not_hashed_bounded_extraction_only",
            }
        )
        outputs.append(file_reference(target.as_posix()))
    shared = yaml.safe_load(Path(settings["shared_config"]).read_text(encoding="utf-8"))
    if not count or not set(shared["dataset"]["months"]) <= set(months):
        raise ValueError("ETL sample must include both declared study months")
    required = shared["profiling"]["required_event_types"]
    if not set(required) <= set(events):
        raise ValueError("ETL sample is missing required event types")
    return {
        "selection": settings["etl"],
        "scope": "bounded_prefix_not_full_source_or_full_user_history",
        "input_sources": sources,
        "output_checksums": outputs,
        "counts": {"sample_events": count},
        "coverage": {
            "months": dict(months),
            "dates_utc": dict(dates),
            "event_types": dict(events),
        },
        "shared_config": file_reference(settings["shared_config"]),
    }


def build_ml(spark, args, settings, output):
    if len(args.input) != 1 or not args.source_manifest:
        raise ValueError("ML sample requires one Silver path and --source-manifest")
    source = read_json(args.source_manifest)
    validate_manifest(source)
    identity = (
        f"run_id={source['run_id']}/stage={source['stage']}"
        f"/attempt_id={source['attempt_id']}"
    )
    if identity != settings["ml"]["source_manifest_id"]:
        raise ValueError("source_manifest_id does not match sampling config")
    expected_input = source["output_uri"].rstrip("/") + "/silver"
    if args.input[0].rstrip("/") != expected_input:
        raise ValueError("ML input must resolve the accepted Silver manifest")
    # Verify accepted bytes before selecting histories (small stage metadata only).
    for reference in source["output_checksums"]:
        if file_reference(reference["uri"]) != reference:
            raise ValueError("source output checksum mismatch")
    events = spark.read.parquet(args.input[0])
    selected = select_user_history(events, settings["ml"]).persist()
    try:
        count = selected.count()
        if not count:
            raise ValueError("ML selection is empty; adjust buckets explicitly")
        selected.write.mode("errorifexists").partitionBy("event_date").parquet(
            output + "/events"
        )
        read_back = spark.read.parquet(output + "/events")
        if (
            read_back.count() != count
            or selected.exceptAll(read_back.select(selected.columns)).limit(1).count()
        ):
            raise ValueError("ML history sample read-back mismatch")
        return {
            "selection": settings["ml"],
            "scope": (
                "all_selected_user_events_in_window_within_declared_silver_snapshot"
            ),
            "input_manifests": [file_reference(args.source_manifest)],
            "output_checksums": output_references(output),
            "counts": {
                "input_silver_events": source["counts"]["silver_events"],
                "sample_events": count,
                "sample_users": selected.select("user_id").distinct().count(),
            },
            "coverage": {
                "months": [
                    row[0]
                    for row in selected.select(F.date_format("event_time", "yyyy-MM"))
                    .distinct()
                    .collect()
                ],
                "event_types": {
                    row.event_type: row["count"]
                    for row in selected.groupBy("event_type").count().collect()
                },
            },
        }
    finally:
        selected.unpersist()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", nargs="+", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--mode", choices=["etl", "ml"], required=True)
    parser.add_argument("--source-manifest")
    args = parser.parse_args(argv)
    spark = None
    started = time.monotonic()
    try:
        if len(set(args.input)) != len(args.input):
            raise ValueError("inputs must be distinct")
        settings = yaml.safe_load(args.config.read_text(encoding="utf-8"))
        stage = "etl_sample" if args.mode == "etl" else "ml_sample"
        output = attempt_path(args.output, args.run_id, stage, args.attempt_id)
        reserve_attempt(output)
        if args.mode == "etl":
            result = build_etl(args, settings, output)
        else:
            spark = create_stage_spark("history-preserving-sample")
            spark.sparkContext.setLogLevel("WARN")
            result = build_ml(spark, args, settings, output)
        result.update(
            sample_version=1,
            status="completed",
            stage=stage,
            run_id=args.run_id,
            attempt_id=args.attempt_id,
            config=file_reference(args.config),
            output_uri=output,
            created_at=datetime.now(timezone.utc).isoformat(),
            duration_seconds=time.monotonic() - started,
        )
        write_json(output + "/manifest.json", result)
        print(f"PASS: {result['counts']}; output={output}")
        return 0
    except Exception as exc:
        print(f"Sample build failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
