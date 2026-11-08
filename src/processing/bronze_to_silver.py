"""Stream CSV records, classify with Spark, and publish validated Silver Parquet."""

import argparse
import csv
from datetime import datetime, timezone
import io
from pathlib import Path
import sys
import time

from pyspark.sql import Window, functions as F, types as T

from common.data_contract import load_contract
from common.manifest import validate_manifest
from common.spark import create_stage_spark
from common.storage import (
    attempt_path,
    file_reference,
    open_text,
    output_references,
    read_json,
    reserve_attempt,
    write_json,
)
from ingestion.profile_input import RAW_COLUMNS


def csv_records(paths):
    """One streaming task per source; csv.reader owns logical record boundaries."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    for uri in paths:
        with open_text(uri) as source:
            reader = csv.reader(source, strict=True)
            if next(reader, None) != RAW_COLUMNS:
                raise ValueError(f"expected exact nine-column header: {uri}")
            for number, row in enumerate(reader, 1):
                buffer.seek(0)
                buffer.truncate()
                writer.writerow(row)
                error = None if len(row) == 9 else f"expected 9 fields, got {len(row)}"
                yield (
                    uri if uri.startswith("gs://") else Path(uri).name,
                    number,
                    [value if value != "" else None for value in row],
                    error,
                    buffer.getvalue().removesuffix("\n"),
                )


def read_raw(spark, paths):
    spark.conf.set("spark.sql.csv.parser.columnPruning.enabled", "false")
    schema = T.StructType(
        [
            T.StructField("source_file", T.StringType(), False),
            T.StructField("record_number", T.LongType(), False),
            T.StructField("raw_fields", T.ArrayType(T.StringType()), False),
            T.StructField("structural_error", T.StringType()),
            T.StructField("csv_record", T.StringType(), False),
        ]
    )
    rows = spark.sparkContext.parallelize(list(map(str, paths)), len(paths))
    raw = spark.createDataFrame(rows.mapPartitions(csv_records), schema)
    # Spark's diagnostic supplements the strict field-count check; canonical CSV
    # and the parsed snapshot are explicitly not byte-exact source text.
    diagnostic_schema = ",".join(f"{name} STRING" for name in RAW_COLUMNS)
    raw = raw.withColumn(
        "diagnostic",
        F.from_csv(
            "csv_record",
            diagnostic_schema + ",_corrupt_record STRING",
            {
                "mode": "PERMISSIVE",
                "columnNameOfCorruptRecord": "_corrupt_record",
                "quote": '"',
                "escape": '"',
                "ignoreLeadingWhiteSpace": "false",
                "ignoreTrailingWhiteSpace": "false",
            },
        ),
    ).withColumn("_corrupt_record", F.col("diagnostic._corrupt_record"))
    for index, name in enumerate(RAW_COLUMNS):
        raw = raw.withColumn(name, F.get("raw_fields", index))
    return raw.drop("csv_record", "diagnostic")


def classify(raw, contract):
    rules = contract["validation"]
    snapshot = F.to_json(
        F.struct(*[F.col(name) for name in RAW_COLUMNS]),
        {"ignoreNullFields": "false"},
    )
    typed = raw.withColumn("parsed_field_snapshot", snapshot).withColumn(
        "event_fingerprint", F.sha2("parsed_field_snapshot", 256)
    )
    typed = typed.withColumn(
        "event_time_parsed",
        F.try_to_timestamp("event_time", F.lit(rules["spark_timestamp_format"])),
    ).withColumn("event_type_parsed", F.regexp_replace("event_type", r"^\s+|\s+$", ""))
    for name in ("product_id", "category_id", "user_id"):
        # Spark's plain BIGINT cast can truncate decimal text; IDs must be integers.
        typed = typed.withColumn(
            name + "_parsed",
            F.when(
                F.col(name).rlike(r"^\s*[+-]?[0-9]+\s*$"),
                F.expr(f"try_cast({name} AS BIGINT)"),
            ),
        )
    typed = typed.withColumn("price_parsed", F.expr("try_cast(price AS DOUBLE)"))
    bad_price = (
        F.col("price_parsed").isNull()
        | F.isnan("price_parsed")
        | F.col("price_parsed").isin(float("inf"), float("-inf"))
        | (F.col("price_parsed") < rules["minimum_price"])
    )
    error = (
        F.when(
            F.col("structural_error").isNotNull()
            | F.col("_corrupt_record").isNotNull(),
            "malformed_csv",
        )
        .when(F.col("event_time_parsed").isNull(), "invalid_event_time")
        .when(
            ~F.date_format("event_time_parsed", "yyyy-MM").isin(
                contract["study_months"]
            ),
            "outside_study_months",
        )
        .when(
            F.col("event_type_parsed").isNull()
            | ~F.col("event_type_parsed").isin(rules["valid_event_types"]),
            "invalid_event_type",
        )
    )
    for name in ("product_id", "category_id", "user_id"):
        error = error.when(
            F.col(name + "_parsed").isNull() | (F.col(name + "_parsed") <= 0),
            "invalid_" + name,
        )
    return typed.withColumn("error_reason", error.when(bad_price, "invalid_price"))


def add_sessions(events, contract):
    order = Window.partitionBy("user_id").orderBy("event_time", "event_fingerprint")
    previous = F.lag("event_time").over(order)
    new = F.when(
        previous.isNull()
        | (
            (F.col("event_time").cast("long") - previous.cast("long"))
            > contract["session"]["new_session_gap_seconds"]
        ),
        1,
    ).otherwise(0)
    events = events.withColumn("new_session", new).withColumn(
        "session_number",
        F.sum("new_session").over(
            order.rowsBetween(Window.unboundedPreceding, Window.currentRow)
        ),
    )
    number = F.col("session_number").cast("string")
    return (
        events.withColumn(
            "user_session",
            F.concat(
                F.col("user_id"),
                F.lit("-"),
                F.when(F.length(number) < 8, F.lpad(number, 8, "0")).otherwise(number),
            ),
        )
        .withColumn("event_date", F.to_date("event_time"))
        .drop("new_session", "session_number")
    )


def split_events(classified, contract):
    quarantine = classified.filter("error_reason IS NOT NULL").select(
        "source_file",
        "record_number",
        "error_reason",
        "structural_error",
        "_corrupt_record",
        "parsed_field_snapshot",
        "raw_fields",
        F.struct(
            *[
                F.col(name + "_parsed").alias(name)
                for name in (
                    "event_time",
                    "product_id",
                    "category_id",
                    "price",
                    "user_id",
                )
            ]
        ).alias("parsed_values"),
    )
    valid = classified.filter("error_reason IS NULL").dropDuplicates(
        ["event_fingerprint"]
    )
    session = F.col("user_session")
    source_valid = F.coalesce(
        (F.length(F.regexp_replace(session, r"\s", "")) > 0)
        & (F.length(session) <= contract["validation"]["source_session_max_length"])
        & ~session.rlike(r"[\x00-\x1F\x7F]"),
        F.lit(False),
    )
    fields = [
        F.col("event_time_parsed").alias("event_time"),
        F.col("event_type_parsed").alias("event_type"),
        F.col("product_id_parsed").alias("product_id"),
        F.col("category_id_parsed").alias("category_id"),
    ]
    for name in ("category_code", "brand"):
        fields.append(
            F.when(F.col(name).isNull() | F.col(name).rlike(r"^\s*$"), "unknown")
            .otherwise(F.col(name))
            .alias(name)
        )
    base = valid.select(
        *fields,
        F.col("price_parsed").alias("price"),
        F.col("user_id_parsed").alias("user_id"),
        session.alias("source_user_session"),
        source_valid.alias("source_user_session_valid"),
        "event_fingerprint",
    )
    return add_sessions(base, contract), quarantine


def validate_outputs(silver, quarantine, counts, contract):
    """Read-back checks run on actual Parquet, before accepting a handoff."""
    for name, frame in (("silver", silver), ("quarantine", quarantine)):
        fields = contract[name]["fields"]
        if set(frame.columns) != {field["name"] for field in fields}:
            raise ValueError(f"{name} schema mismatch")
        actual_types = dict(frame.dtypes)
        types = {"long": "bigint", "array<string>": "array<string>"}
        for field in fields:
            wanted = types.get(field["type"], field["type"])
            actual = actual_types[field["name"]]
            if not (
                actual == wanted or wanted == "struct" and actual.startswith("struct<")
            ):
                raise ValueError(f"{name}.{field['name']} type mismatch: {actual}")
        bad = F.lit(False)
        for field in fields:
            if not field["nullable"]:
                bad = bad | F.col(field["name"]).isNull()
        if frame.filter(bad).limit(1).count():
            raise ValueError(f"{name} has forbidden nulls")
    if silver.count() != counts["silver_events"]:
        raise ValueError("Silver read-back count mismatch")
    if quarantine.count() != counts["quarantine_events"]:
        raise ValueError("quarantine read-back count mismatch")
    if silver.select("event_fingerprint").distinct().count() != counts["silver_events"]:
        raise ValueError("Silver fingerprint is not unique")
    if silver.filter(F.col("event_date") != F.to_date("event_time")).limit(1).count():
        raise ValueError("UTC date partition mismatch")
    if counts["etl_input_events"] != sum(
        counts[name]
        for name in ("silver_events", "duplicates_removed", "quarantine_events")
    ):
        raise ValueError("raw != silver + duplicates + quarantine")


def run_stage(spark, args):
    started = time.monotonic()
    contract = load_contract(args.config)
    output = attempt_path(args.output, args.run_id, "bronze_to_silver", args.attempt_id)
    sources = [file_reference(path) for path in args.input]
    input_manifests = []
    if getattr(args, "input_manifest", None):
        selection = read_json(args.input_manifest)
        if selection.get("status") != "completed":
            raise ValueError("input selection manifest must be completed")
        entries = selection.get("output_checksums") or [selection["source"]]
        # Bronze adds upload metadata; only URI/checksum/size identify input bytes.
        declared = {
            item["uri"]: {key: item[key] for key in ("uri", "sha256", "bytes")}
            for item in entries
        }
        if len(declared) != len(sources) or any(
            declared.get(item["uri"]) != item for item in sources
        ):
            raise ValueError("input bytes differ from the selection manifest")
        input_manifests.append(file_reference(args.input_manifest))
    config = file_reference(args.config)
    shared_config = file_reference(contract["shared_config"])
    # --files supplies driver-local basenames, while published manifests must
    # resolve the original immutable config URIs from any consumer machine.
    for reference, uri in (
        (config, getattr(args, "config_uri", None)),
        (shared_config, getattr(args, "shared_config_uri", None)),
    ):
        if uri:
            original = file_reference(uri)
            if (original["sha256"], original["bytes"]) != (
                reference["sha256"],
                reference["bytes"],
            ):
                raise ValueError("distributed config differs from its original URI")
            reference["uri"] = uri
    package = file_reference(args.python_package) if args.python_package else None
    reserve_attempt(output)
    classified = classify(read_raw(spark, args.input), contract).persist()
    silver = None
    try:
        reasons = {
            row.error_reason: row["count"]
            for row in classified.groupBy("error_reason").count().collect()
        }
        raw_count = sum(reasons.values())
        if not raw_count:
            raise ValueError("input has no events")
        silver, quarantine = split_events(classified, contract)
        silver = silver.persist()
        silver_count = silver.count()
        quarantine_count = raw_count - reasons.get(None, 0)
        counts = {
            "etl_input_events": raw_count,
            "silver_events": silver_count,
            "duplicates_removed": reasons.get(None, 0) - silver_count,
            "quarantine_events": quarantine_count,
        }
        writer = silver.write.mode("errorifexists")
        # An empty partitioned write has no data files/schema to read back.
        if silver_count:
            writer = writer.partitionBy("event_date")
        writer.parquet(output + "/silver")
        quarantine.write.mode("errorifexists").parquet(output + "/quarantine")
        read_silver = spark.read.option("basePath", output + "/silver").parquet(
            output + "/silver"
        )
        read_quarantine = spark.read.parquet(output + "/quarantine")
        validate_outputs(read_silver, read_quarantine, counts, contract)
        manifest = {
            "status": "completed",
            "stage": "bronze_to_silver",
            "run_id": args.run_id,
            "attempt_id": args.attempt_id,
            "code_sha": args.code_sha,
            "contract_version": contract["contract_version"],
            "input_manifests": input_manifests,
            "input_sources": sources + [shared_config],
            "config": config,
            "python_package": package,
            "output_uri": output,
            "output_checksums": output_references(output),
            "counts": counts,
            "error_reason_counts": {
                key: value for key, value in reasons.items() if key
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": time.monotonic() - started,
            "runtime": {"spark": spark.version, "timezone": "UTC"},
            "input_partitions": classified.rdd.getNumPartitions(),
            "silver_partitions": silver.rdd.getNumPartitions(),
        }
        validate_manifest(manifest)
        write_json(output + "/manifest.json", manifest)
        return manifest
    finally:
        classified.unpersist()
        if silver is not None:
            silver.unpersist()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", nargs="+", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--code-sha", required=True)
    parser.add_argument("--python-package")
    parser.add_argument("--input-manifest", help="accepted raw sample/Bronze selection")
    parser.add_argument(
        "--config-uri", help="original immutable URI for --files config"
    )
    parser.add_argument(
        "--shared-config-uri", help="original shared project config URI"
    )
    args = parser.parse_args(argv)
    spark = None
    try:
        if len(set(args.input)) != len(args.input):
            raise ValueError("inputs must be distinct")
        spark = create_stage_spark("bronze-to-silver")
        spark.sparkContext.setLogLevel("WARN")
        result = run_stage(spark, args)
        print(f"PASS: {result['counts']}; output={result['output_uri']}")
        return 0
    except Exception as exc:
        # Spark wraps executor CSV/I/O failures; keep the CLI nonzero in every case.
        print(f"Silver stage failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
