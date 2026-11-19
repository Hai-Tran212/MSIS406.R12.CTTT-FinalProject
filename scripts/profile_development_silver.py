"""Profile a bounded, immutable development Silver snapshot without model fitting.

Only files selected by the existing ML development-input guard are opened.
Price summaries describe event rows, not independent products or revenue.
Outputs are aggregate JSON/CSV tables; raw user IDs are never exported.
"""

import argparse
import csv
import json
import math
from pathlib import Path
import time

from pyspark.sql import functions as F

from check_ml_readiness import inspect_inputs
from common.data_contract import load_contract
from common.spark import create_local_spark
from common.storage import file_reference, write_json
from models.preparation import validate_silver
from models.prepare_training_data import development_inputs


def records(frame):
    return json.loads(
        json.dumps([row.asDict() for row in frame.collect()], default=str)
    )


def price_summary(frame):
    stats = (
        frame.agg(
            F.count("price").alias("observations"),
            F.min("price").alias("min"),
            F.max("price").alias("max"),
            F.avg("price").alias("mean"),
            F.stddev_samp("price").alias("sample_stddev"),
        )
        .first()
        .asDict()
    )
    stats["quantiles"] = dict(
        zip(
            ("p25", "p50", "p75", "p95", "p99"),
            frame.approxQuantile("price", [0.25, 0.5, 0.75, 0.95, 0.99], 0),
        )
    )
    return stats


def profile(events, protocol):
    """Aggregate already validated development events; never alter the cohort."""
    boundary = protocol["windows"]["development_holdout"]["start"]
    events = events.withColumn(
        "window",
        F.when(
            F.col("event_time") < F.to_timestamp(F.lit(boundary)), "train"
        ).otherwise("holdout"),
    )
    total = events.count()
    if total == 0:
        raise ValueError("EDA requires nonempty development events")
    totals = records(
        events.agg(
            F.countDistinct("user_id").alias("users"),
            F.countDistinct("product_id").alias("products"),
            F.countDistinct("category_id").alias("category_ids"),
            F.countDistinct("category_code").alias("category_codes_including_unknown"),
            F.min("event_date").alias("first_date"),
            F.max("event_date").alias("last_date"),
            F.sum(F.when(F.col("price") == 0, 1).otherwise(0)).alias(
                "zero_price_events"
            ),
        )
    )[0]
    totals["events"] = total
    daily = records(
        events.groupBy("event_date", "window")
        .agg(
            F.count("*").alias("events"),
            F.countDistinct("user_id").alias("users"),
            F.countDistinct("product_id").alias("products"),
            F.sum(F.when(F.col("event_type") == "purchase", 1).otherwise(0)).alias(
                "purchases"
            ),
        )
        .orderBy("event_date")
    )
    event_types = records(
        events.groupBy("window", "event_type").count().orderBy("window", "event_type")
    )
    windows = records(
        events.groupBy("window")
        .agg(
            F.count("*").alias("events"),
            F.countDistinct("user_id").alias("users"),
            F.countDistinct("product_id").alias("products"),
            F.countDistinct("event_date").alias("active_dates"),
        )
        .orderBy("window")
    )
    category_codes = records(
        events.groupBy("category_code")
        .agg(
            F.count("*").alias("events"),
            F.countDistinct("user_id").alias("users"),
            F.countDistinct("product_id").alias("products"),
        )
        .orderBy(F.desc("events"), "category_code")
    )
    activity = events.groupBy("user_id").count()
    histogram = records(
        activity.groupBy("count")
        .count()
        .toDF("events_per_user", "users")
        .orderBy("events_per_user")
    )
    activity_stats = (
        activity.agg(
            F.min("count").alias("min"),
            F.max("count").alias("max"),
            F.avg("count").alias("mean"),
        )
        .first()
        .asDict()
    )
    activity_stats["quantiles"] = dict(
        zip(
            ("p50", "p90", "p99"),
            activity.approxQuantile("count", [0.5, 0.9, 0.99], 0),
        )
    )
    top_n = max(1, math.ceil(totals["users"] * 0.01))
    activity_stats["top_one_percent_users_rounded_up"] = top_n
    activity_stats["top_one_percent_event_share"] = (
        activity.orderBy(F.desc("count")).limit(top_n).agg(F.sum("count")).first()[0]
        / total
    )
    train_users = events.filter(F.col("window") == "train").select("user_id").distinct()
    holdout_users = (
        events.filter(F.col("window") == "holdout").select("user_id").distinct()
    )
    overlap = {
        "both_windows": train_users.join(holdout_users, "user_id").count(),
        "train_only": train_users.join(holdout_users, "user_id", "left_anti").count(),
        "holdout_only": holdout_users.join(train_users, "user_id", "left_anti").count(),
    }
    nulls = (
        events.agg(
            *[
                F.sum(F.col(column).isNull().cast("int")).alias(column)
                for column in events.columns
                if column != "window"
            ]
        )
        .first()
        .asDict()
    )
    prices = {"all": price_summary(events)}
    for window in ("train", "holdout"):
        prices[window] = price_summary(events.filter(F.col("window") == window))
    bounds = [0, 1, 10, 50, 100, 250, 500, 1000, 2000]
    band = F.lit(len(bounds) - 1)
    for index in reversed(range(len(bounds) - 1)):
        band = F.when(F.col("price") < bounds[index + 1], index).otherwise(band)
    band_counts = {
        row.band: row["count"]
        for row in events.withColumn("band", band).groupBy("band").count().collect()
    }
    price_bands = [
        {
            "lower_inclusive": lower,
            "upper_exclusive": bounds[index + 1] if index + 1 < len(bounds) else None,
            "events": band_counts.get(index, 0),
        }
        for index, lower in enumerate(bounds)
    ]
    if not (
        sum(row["events"] for row in daily)
        == sum(row["count"] for row in event_types)
        == sum(row["events"] for row in category_codes)
        == sum(row["events_per_user"] * row["users"] for row in histogram)
        == sum(row["events"] for row in price_bands)
        == total
    ):
        raise ValueError("EDA aggregates do not reconcile")
    if sum(overlap.values()) != totals["users"]:
        raise ValueError("User overlap does not reconcile")
    return {
        "train_holdout_boundary_utc": boundary,
        "totals": totals,
        "daily": daily,
        "window_event_types": event_types,
        "windows": windows,
        "category_codes": category_codes,
        "user_activity_histogram": histogram,
        "user_activity": activity_stats,
        "user_window_overlap": overlap,
        "null_events_by_column": nulls,
        "prices": prices,
        "price_bands": price_bands,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-manifest", required=True)
    parser.add_argument("--config", default="configs/evaluation_protocol.yaml")
    parser.add_argument("--als-config", default="configs/als.yaml")
    parser.add_argument("--serving-config", default="configs/serving.yaml")
    parser.add_argument("--max-events", type=int, default=20000)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("EDA output exists; use a new attempt")
    started = time.monotonic()
    source, protocol, _, root, selected, upstream = inspect_inputs(args)
    spark = create_local_spark("bounded-development-silver-eda")
    spark.sparkContext.setLogLevel("WARN")
    events = None
    try:
        events = (
            spark.read.option("basePath", root.as_posix())
            .parquet(*[ref["uri"] for ref in selected])
            .cache()
        )
        count = events.limit(args.max_events + 1).count()
        if count > args.max_events or count != source["counts"]["silver_events"]:
            raise ValueError(
                "EDA requires a bounded, wholly development Silver snapshot"
            )
        validate_silver(events, load_contract(protocol["silver_contract"]))
        result = profile(events, protocol)
        _, checked, current = development_inputs(
            args.input, args.input_manifest, protocol
        )
        if checked != selected or current != upstream:
            raise ValueError("Input identity changed during EDA")
        output.mkdir(parents=True, exist_ok=False)
        tables = []
        for name in (
            "daily",
            "window_event_types",
            "windows",
            "category_codes",
            "user_activity_histogram",
            "price_bands",
        ):
            path = output / f"{name}.csv"
            with path.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=result[name][0].keys())
                writer.writeheader()
                writer.writerows(result[name])
            tables.append(file_reference(path.as_posix()))
        result.update(
            status="completed",
            kind="development_silver_eda_not_model_evaluation",
            input_manifest=upstream,
            input_sources=selected,
            protocol=file_reference(args.config),
            inspection_code=file_reference(__file__),
            output_tables=tables,
            runtime={
                "spark": spark.version,
                "master": spark.sparkContext.master,
                "timezone": spark.conf.get("spark.sql.session.timeZone"),
            },
            duration_seconds=time.monotonic() - started,
            final_test_data_read=False,
            model_trained=False,
            limitations=[
                "Descriptive statistics cover only the supplied development cohort.",
                "Hash sampling and coverage do not prove representativeness.",
                "Price statistics weight event rows, not unique products or revenue.",
                "Price quantiles use Spark exact rank quantiles (relativeError=0).",
                "Development holdout is inspected; no independent-test claim is made.",
            ],
        )
        write_json((output / "profile.json").as_posix(), result)
        print(f"PASS: development EDA; events={count}; output={output}")
    finally:
        if events is not None:
            events.unpersist()
        spark.stop()


if __name__ == "__main__":
    main()
