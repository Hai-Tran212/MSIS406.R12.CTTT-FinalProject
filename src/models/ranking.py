"""Validate ranked lists and evaluate every member of a frozen population.

Intuition: a model must not improve its mean score by omitting difficult users.
Start from evaluation users, attach their labels, then left-join predictions.
Missing rows and empty lists contribute zero; malformed lists fail explicitly.

Schema: labels are (user_idx int, relevant array<int>); users have user_idx int;
the candidate catalog maps item_idx int to raw product_id BIGINT. Predictions
contain user_idx and recommendations array<struct<item_idx:int,score:double>>.
Array order is rank order: score descending, then raw product_id ascending.

Pipeline: validate keys/catalog/arrays -> check eligibility and ordering -> pair
every evaluation user -> compute per-user AP/recall -> average and count coverage.
Only scalar summaries reach the driver. All user/item processing uses Spark SQL.
"""

from pyspark.sql import Window, functions as F


RECOMMENDATIONS = "array<struct<item_idx:int,score:double>>"
PREDICTION_SCHEMA = {"user_idx": "int", "recommendations": RECOMMENDATIONS}
USER_METRIC_SCHEMA = {
    "user_idx": "int",
    "recommendation_count": "int",
    "relevant_count": "int",
    "hits": "int",
    "ap_at_k": "double",
    "recall_at_k": "double",
}


def check_schema(frame, expected, name):
    if dict(frame.dtypes) != expected:
        raise ValueError(f"{name}: schema differs from the ranking contract")


def check_rows(frame, invalid, message):
    if frame.filter(invalid).limit(1).count():
        raise ValueError(message)


def check_unique(frame, keys, name):
    if frame.groupBy(*keys).count().filter("count > 1").limit(1).count():
        raise ValueError(f"{name}: duplicate keys")


def validate_users(users):
    check_schema(users, {"user_idx": "int"}, "users")
    check_rows(
        users,
        F.col("user_idx").isNull() | (F.col("user_idx") < 0),
        "users: invalid indexed ID",
    )
    check_unique(users, ["user_idx"], "users")
    count = users.count()
    if not count:
        raise ValueError("users: population must not be empty")
    return count


def validate_catalog(catalog):
    check_schema(catalog, {"product_id": "bigint", "item_idx": "int"}, "catalog")
    check_rows(
        catalog,
        F.col("product_id").isNull()
        | F.col("item_idx").isNull()
        | (F.col("product_id") <= 0)
        | (F.col("item_idx") < 0),
        "catalog: invalid ID mapping",
    )
    for key in ("product_id", "item_idx"):
        check_unique(catalog, [key], "catalog")
    count = catalog.count()
    if not count:
        raise ValueError("catalog: candidates must not be empty")
    return count


def effective_k(k, candidate_count):
    if type(k) is not int or k < 1:
        raise ValueError("K must be a positive integer")
    return min(k, candidate_count)


def validate_predictions(predictions, catalog, k_effective):
    """Validate stored order rather than silently repairing a model's predictions."""
    check_schema(predictions, PREDICTION_SCHEMA, "predictions")
    check_unique(predictions, ["user_idx"], "predictions")
    items = F.transform("recommendations", lambda row: row.item_idx)
    invalid_entry = F.exists(
        "recommendations",
        lambda row: row.isNull()
        | row.item_idx.isNull()
        | row.score.isNull()
        | F.isnan(row.score)
        | row.score.isin(float("inf"), float("-inf")),
    )
    check_rows(
        predictions,
        F.col("user_idx").isNull()
        | (F.col("user_idx") < 0)
        | F.col("recommendations").isNull()
        | (F.size("recommendations") > k_effective)
        | (F.size(items) != F.size(F.array_distinct(items)))
        | invalid_entry,
        "predictions: invalid, duplicate or oversized recommendation list",
    )
    ranked = predictions.select(
        "user_idx", F.posexplode("recommendations").alias("position", "entry")
    ).select("user_idx", "position", "entry.*")
    ordered = ranked.join(catalog, "item_idx", "left")
    window = Window.partitionBy("user_idx").orderBy("position")
    ordered = ordered.withColumn("previous_score", F.lag("score").over(window))
    ordered = ordered.withColumn("previous_product", F.lag("product_id").over(window))
    check_rows(
        ordered,
        F.col("product_id").isNull()
        | (F.col("score") > F.col("previous_score"))
        | (
            (F.col("score") == F.col("previous_score"))
            & (F.col("product_id") < F.col("previous_product"))
        ),
        "predictions: unknown candidate or incorrect ranking order",
    )


def evaluate_ranking(predictions, labels, users, catalog, k):
    """Return per-user diagnostics plus a scalar report, independent of model type.

    AP divides summed precision at relevant ranks by min(K, number of labels).
    Recall divides hits by the complete eligible label count. Coverage uses only
    the frozen population's recommendations, including non-relevant candidates.
    A short or absent list never shrinks either metric's denominator.
    """
    candidate_count = validate_catalog(catalog)
    k_effective = effective_k(k, candidate_count)
    population = validate_users(users)
    check_schema(labels, {"user_idx": "int", "relevant": "array<int>"}, "labels")
    check_unique(labels, ["user_idx"], "labels")
    check_rows(
        labels,
        F.col("relevant").isNull()
        | (F.size("relevant") == 0)
        | (F.size("relevant") != F.size(F.array_distinct("relevant")))
        | F.exists("relevant", lambda item: item.isNull()),
        "labels: each user needs distinct non-null relevant items",
    )
    population_labels = users.withColumn("eligible", F.lit(True)).join(
        labels, "user_idx", "full"
    )
    check_rows(
        population_labels,
        F.col("eligible").isNull() | F.col("relevant").isNull(),
        "labels must match the frozen evaluation users exactly",
    )
    unknown_labels = labels.select(F.explode("relevant").alias("item_idx")).join(
        catalog, "item_idx", "left_anti"
    )
    if unknown_labels.limit(1).count():
        raise ValueError("labels: relevant items must belong to the candidate catalog")
    validate_predictions(predictions, catalog, k_effective)

    # Never start this join from predictions: missing users must remain present.
    paired = users.join(labels, "user_idx").join(predictions, "user_idx", "left")
    paired = paired.withColumn(
        "recommendations",
        F.coalesce("recommendations", F.array().cast(RECOMMENDATIONS)),
    ).withColumn("predicted", F.transform("recommendations", lambda row: row.item_idx))

    def add_rank(accumulator, item):
        # This builds a SQL expression, not a Python UDF. Each bounded list is
        # scanned in order, carrying cumulative hits and precision-at-hit sum.
        hit = F.array_contains(F.col("relevant"), item).cast("int")
        rank = accumulator["rank"] + 1
        hits = accumulator["hits"] + hit
        precision = F.when(hit == 1, hits / rank).otherwise(F.lit(0.0))
        return F.struct(
            rank.alias("rank"),
            hits.alias("hits"),
            (accumulator["precision_sum"] + precision).alias("precision_sum"),
        )

    initial = F.struct(
        F.lit(0).alias("rank"),
        F.lit(0).alias("hits"),
        F.lit(0.0).alias("precision_sum"),
    )
    scored = paired.withColumn("totals", F.aggregate("predicted", initial, add_rank))
    per_user = scored.select(
        "user_idx",
        F.size("predicted").alias("recommendation_count"),
        F.size("relevant").alias("relevant_count"),
        F.col("totals.hits").alias("hits"),
        (F.col("totals.precision_sum") / F.least(F.lit(k), F.size("relevant"))).alias(
            "ap_at_k"
        ),
        (F.col("totals.hits") / F.size("relevant")).alias("recall_at_k"),
    )
    summary = (
        per_user.agg(
            F.count(F.when(F.col("recommendation_count") == 0, 1)).alias(
                "missing_prediction_users"
            ),
            F.avg("ap_at_k").alias("map_at_k"),
            F.avg("recall_at_k").alias("recall_at_k"),
        )
        .first()
        .asDict()
    )
    covered = paired.select(F.explode("predicted").alias("item_idx")).distinct().count()
    report = {
        **summary,
        "k_requested": k,
        "k_effective": k_effective,
        "candidate_items": candidate_count,
        "generated_users": predictions.count(),
        "evaluation_users": population,
        "catalog_coverage_at_k": covered / candidate_count,
    }
    return per_user, report
