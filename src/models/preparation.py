"""Turn development Silver events into leakage-free ML artifacts.

Intuition: a future purchase can label an experiment, but cannot change what the
model knew during training. Build users and candidates only after filtering time
and positive weights, then freeze eligible labels independently of predictions.

Schema: input is the complete typed Silver schema. Outputs are indexed positive
user-item preferences, raw-to-int mappings, one relevant-item array per eligible
user, and a separate evaluation-user table. Raw IDs remain BIGINT in mappings.

Pipeline: validate Silver -> split time -> aggregate positive weights -> index
train IDs -> count cold purchase pairs -> build eligible labels and users.
The context manager caches reused frames and releases them after the caller's I/O.
"""

from contextlib import contextmanager

from pyspark.sql import Window, functions as F

from models.protocol import utc_timestamp, validate_protocol


OUTPUT_SCHEMAS = {
    "train_interactions": {
        "user_idx": "int",
        "item_idx": "int",
        "preference": "double",
    },
    "user_mapping": {"user_id": "bigint", "user_idx": "int"},
    "item_mapping": {"product_id": "bigint", "item_idx": "int"},
    "development_labels": {"user_idx": "int", "relevant": "array<int>"},
    "evaluation_users": {"user_idx": "int"},
}
OUTPUT_COUNTS = {
    "train_interactions": "train_interactions",
    "user_mapping": "train_users",
    "item_mapping": "train_items",
    "development_labels": "evaluation_users",
    "evaluation_users": "evaluation_users",
}


def validate_silver(events, contract):
    """Check actual values: Parquet's nullable metadata does not prove row validity."""
    expected = {
        field["name"]: {"long": "bigint"}.get(field["type"], field["type"])
        for field in contract["silver"]["fields"]
    }
    if dict(events.dtypes) != expected:
        raise ValueError("Silver schema/types differ from the declared contract")
    if events.sparkSession.conf.get("spark.sql.session.timeZone") != "UTC":
        raise ValueError("ML preparation requires Spark timezone UTC")
    bad = F.lit(False)
    for field in contract["silver"]["fields"]:
        if not field["nullable"]:
            bad = bad | F.col(field["name"]).isNull()
    for name in ("user_id", "product_id", "category_id"):
        bad = bad | (F.col(name) <= 0)
    bad = (
        bad
        | ~F.col("event_type").isin(contract["validation"]["valid_event_types"])
        | F.isnan("price")
        | F.col("price").isin(float("inf"), float("-inf"))
        | (F.col("price") < 0)
        | (F.col("event_date") != F.to_date("event_time"))
        | ~F.date_format("event_time", "yyyy-MM").isin(contract["study_months"])
        | ~F.col("event_fingerprint").rlike(r"^[0-9a-f]{64}$")
        | ~F.col("user_session").rlike(r"^[0-9]+-[0-9]{8,}$")
        | (F.substring_index("user_session", "-", 1) != F.col("user_id").cast("string"))
    )
    for name in ("brand", "category_code"):
        bad = bad | F.col(name).rlike(r"^\s*$")
    if events.filter(bad).limit(1).count():
        raise ValueError("Silver contains invalid required values")
    if events.groupBy("event_fingerprint").count().filter("count > 1").limit(1).count():
        raise ValueError("Silver fingerprints must be unique")


def in_window(events, window):
    """Half-open UTC bounds place cutoff events in exactly one split."""
    return events.filter(
        (F.col("event_time") >= F.lit(utc_timestamp(window["start"])))
        & (F.col("event_time") < F.lit(utc_timestamp(window["end"])))
    )


@contextmanager
def prepare_development(events, protocol, contract, *, require_evaluation_users=True):
    """Keep only train knowledge while preparing future labels.

    The caller owns the input boundary: the CLI selects development files before
    reading them. Direct DataFrame tests may also contain synthetic final events;
    these are excluded from development artifacts and split diagnostics. The
    input counter still describes every row supplied by the caller.
    Readiness inspection may explicitly allow empty evaluation users to report
    why an input is blocked. Training stages retain the default hard failure.
    """
    cached = []

    def cache(frame):
        cached.append(frame.persist())
        return cached[-1]

    try:
        validate_protocol(protocol, contract)
        events = cache(events)
        validate_silver(events, contract)
        windows = protocol["windows"]
        train = in_window(events, windows["development_train"])
        holdout = in_window(events, windows["development_holdout"])
        weights = F.create_map(
            *[
                F.lit(value)
                for pair in protocol["event_weights"].items()
                for value in pair
            ]
        )
        weighted = train.withColumn(
            "event_weight", weights[F.col("event_type")]
        ).filter("event_weight > 0")
        preferences = cache(
            weighted.groupBy("user_id", "product_id").agg(
                F.sum("event_weight").cast("double").alias("preference")
            )
        )
        invalid = preferences.filter(
            F.col("preference").isNull()
            | F.isnan("preference")
            | F.col("preference").isin(float("inf"), float("-inf"))
            | (F.col("preference") <= 0)
        ).count()
        if invalid:
            raise ValueError(
                f"invalid aggregated preference count={invalid}; refusing ID mappings"
            )
        pair_count = preferences.count()
        if not pair_count:
            raise ValueError("train has no positive interactions")

        mappings = []
        cardinalities = []
        for raw, indexed in (("user_id", "user_idx"), ("product_id", "item_idx")):
            ids = preferences.select(raw).distinct()
            count = ids.count()
            if count > 2**31 - 1:
                raise ValueError(f"{indexed} cardinality exceeds Spark integer range")
            # Sort narrow ID tables once. Pilot must measure this global window's cost.
            mapping = cache(
                ids.withColumn(
                    indexed, (F.row_number().over(Window.orderBy(raw)) - 1).cast("int")
                )
            )
            mappings.append(mapping)
            cardinalities.append(count)
        user_map, item_map = mappings
        indexed = cache(
            preferences.join(user_map, "user_id")
            .join(item_map, "product_id")
            .select("user_idx", "item_idx", "preference")
        )

        purchases = holdout.filter(F.col("event_type") == protocol["target_event"])
        pairs = cache(
            purchases.select("user_id", "product_id")
            .distinct()
            .join(user_map, "user_id", "left")
            .join(item_map, "product_id", "left")
        )
        cold_user, cold_item = F.col("user_idx").isNull(), F.col("item_idx").isNull()
        eligible = ~cold_user & ~cold_item
        summary = (
            pairs.agg(
                F.count("*").alias("distinct_purchase_pairs"),
                F.countDistinct("user_id").alias("raw_label_users"),
                F.countDistinct("product_id").alias("raw_label_items"),
                F.countDistinct(F.when(cold_user, F.col("user_id"))).alias(
                    "cold_users"
                ),
                F.countDistinct(F.when(cold_item, F.col("product_id"))).alias(
                    "cold_items"
                ),
                F.count(F.when(cold_user, 1)).alias("cold_user_pairs"),
                F.count(F.when(cold_item, 1)).alias("cold_item_pairs"),
                F.count(F.when(cold_user & cold_item, 1)).alias("both_cold_pairs"),
                F.count(F.when(eligible, 1)).alias("eligible_pairs"),
            )
            .first()
            .asDict()
        )
        labels = cache(
            pairs.filter(eligible)
            .groupBy("user_idx")
            .agg(F.sort_array(F.collect_set("item_idx")).alias("relevant"))
        )
        evaluation_count = labels.count()
        if not evaluation_count and require_evaluation_users:
            raise ValueError(
                "development has no eligible evaluation users; "
                f"cold_user_pairs={summary['cold_user_pairs']}, "
                f"cold_item_pairs={summary['cold_item_pairs']}"
            )
        counts = {
            **summary,
            "input_silver_events": events.count(),
            "train_events": train.count(),
            "development_holdout_events": holdout.count(),
            "weighted_train_events": weighted.count(),
            "train_users": cardinalities[0],
            "train_items": cardinalities[1],
            "train_interactions": pair_count,
            "purchase_events": purchases.count(),
            "evaluation_users": evaluation_count,
            "excluded_label_users": summary["raw_label_users"] - evaluation_count,
        }
        artifacts = {
            "train_interactions": indexed,
            "user_mapping": user_map,
            "item_mapping": item_map,
            "development_labels": labels,
            "evaluation_users": labels.select("user_idx"),
        }
        yield artifacts, counts
    finally:
        for frame in reversed(cached):
            frame.unpersist()


def validate_readback(actual, expected, counts):
    """A successful write must preserve schema, required values and every output row."""
    if set(actual) != set(OUTPUT_SCHEMAS) or set(expected) != set(OUTPUT_SCHEMAS):
        raise ValueError("preparation requires all five output tables")
    for name, frame in actual.items():
        if dict(frame.dtypes) != OUTPUT_SCHEMAS[name]:
            raise ValueError(f"{name}: output schema mismatch")
        if frame.count() != counts[OUTPUT_COUNTS[name]]:
            raise ValueError(f"{name}: read-back count mismatch")
        bad = F.lit(False)
        for column in frame.columns:
            bad = bad | F.col(column).isNull()
        if frame.filter(bad).limit(1).count():
            raise ValueError(f"{name}: forbidden output nulls")
        if (
            expected[name]
            .exceptAll(frame.select(expected[name].columns))
            .limit(1)
            .count()
        ):
            raise ValueError(f"{name}: read-back values differ")
