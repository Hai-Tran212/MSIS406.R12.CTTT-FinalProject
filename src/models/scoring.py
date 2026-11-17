"""Exact ALS top-K with a bounded score table and explicitly owned disk state.

Spark still computes every requested user/candidate dot product. Only one
user/item block is scored at a time. Top-K of each disjoint item block is
sufficient for global top-K under the same score/raw-product-ID ordering.
The context owns executor-local disk checkpoints; consume predictions before
leaving it. Losing a checkpoint fails the attempt rather than publishing a
partial result. Dynamic allocation must be disabled for this execution mode.
"""

from contextlib import contextmanager

from pyspark import StorageLevel
from pyspark.sql import Window, functions as F

from models.ranking import effective_k, validate_catalog, validate_users


def validate_block_config(settings):
    if not isinstance(settings, dict) or set(settings) != {
        "strategy",
        "user_block_size",
        "item_block_size",
    }:
        raise ValueError("ALS scoring requires explicit strategy and block sizes")
    if settings["strategy"] != "blockwise_exact":
        raise ValueError("unsupported ALS scoring strategy")
    for key in ("user_block_size", "item_block_size"):
        if type(settings[key]) is not int or not 0 < settings[key] <= 2**31 - 1:
            raise ValueError(f"ALS {key} must be a positive signed-int value")


def validate_scoring_request(model, users, catalog, k, max_scoring_pairs):
    """Shared guards for the Cartesian reference and blockwise implementations."""
    if model.getColdStartStrategy() != "nan":
        raise ValueError("ALS scoring requires the declared nan cold-start policy")
    candidates, requested = validate_catalog(catalog), validate_users(users)
    k_effective = effective_k(k, candidates)
    if type(max_scoring_pairs) is not int or max_scoring_pairs < 1:
        raise ValueError("max_scoring_pairs must be a positive integer")
    if requested * candidates > max_scoring_pairs:
        raise ValueError("ALS scoring pairs exceed the local limit before cross join")
    model_users = model.userFactors.select(F.col("id").alias("user_idx"))
    model_items = model.itemFactors.select(F.col("id").alias("item_idx"))
    expected_items = catalog.select("item_idx")
    if (
        model_items.exceptAll(expected_items)
        .unionByName(expected_items.exceptAll(model_items))
        .limit(1)
        .count()
    ):
        raise ValueError("ALS model items differ from the frozen catalog")
    cold_users = users.join(model_users, "user_idx", "left_anti").count()
    return (
        k_effective,
        model_users,
        {
            "requested_users": requested,
            "cold_generation_users": cold_users,
            "scored_pairs": requested * candidates,
        },
    )


def _batches(frame, key, size):
    """Keyset pagination bounds driver collection even for sparse integer IDs."""
    previous = -1
    while True:
        rows = frame.filter(F.col(key) > previous).orderBy(key).limit(size).collect()
        if not rows:
            return
        yield rows
        previous = rows[-1][key]
        if len(rows) < size:
            return


def _top_rows(scores, k):
    order = Window.partitionBy("user_idx").orderBy(F.desc("score"), F.asc("product_id"))
    return (
        scores.withColumn("rank", F.row_number().over(order))
        .filter(F.col("rank") <= k)
        .drop("rank")
    )


def _lists(rows):
    order = Window.partitionBy("user_idx").orderBy(F.desc("score"), F.asc("product_id"))
    ranked = rows.withColumn("rank", F.row_number().over(order))
    return (
        ranked.groupBy("user_idx")
        .agg(
            F.sort_array(F.collect_list(F.struct("rank", "item_idx", "score"))).alias(
                "ranked"
            )
        )
        .select(
            "user_idx",
            F.transform(
                "ranked",
                lambda row: F.struct(
                    row.item_idx.alias("item_idx"), row.score.alias("score")
                ),
            ).alias("recommendations"),
        )
    )


@contextmanager
def recommend_als_blockwise(
    model, users, catalog, k, max_scoring_pairs, *, user_block_size, item_block_size
):
    settings = {
        "strategy": "blockwise_exact",
        "user_block_size": user_block_size,
        "item_block_size": item_block_size,
    }
    validate_block_config(settings)
    spark = users.sparkSession
    if (
        spark.sparkContext.getConf()
        .get("spark.dynamicAllocation.enabled", "false")
        .lower()
        == "true"
    ):
        raise ValueError("blockwise ALS requires dynamic allocation disabled")
    k_effective, model_users, diagnostics = validate_scoring_request(
        model, users, catalog, k, max_scoring_pairs
    )
    owned = []
    finished = []
    stats = {
        **settings,
        "blocks_scored": 0,
        "max_block_pairs": 0,
        "retained_topk_rows": 0,
        "checkpoint_storage": "executor_local_disk",
    }

    def materialize(frame):
        # Persist the RDD itself so its storage can be reliably released. A
        # DataFrame.unpersist() does not own an internal local-checkpoint RDD.
        rdd = frame.rdd.persist(StorageLevel.DISK_ONLY)
        owned.append(rdd)
        rdd.localCheckpoint()
        count = rdd.count()
        return spark.createDataFrame(rdd, frame.schema), rdd, count

    def release(rdd):
        rdd.unpersist(blocking=True)
        owned.remove(rdd)

    try:
        for user_rows in _batches(users, "user_idx", user_block_size):
            user_block = spark.createDataFrame(user_rows, users.schema)
            best, best_rdd, best_count = None, None, 0
            for item_rows in _batches(catalog, "item_idx", item_block_size):
                item_block = spark.createDataFrame(item_rows, catalog.schema)
                pairs = user_block.crossJoin(item_block)
                scores = (
                    model.transform(pairs)
                    .select(
                        "user_idx",
                        "item_idx",
                        "product_id",
                        F.col("prediction").cast("double").alias("score"),
                    )
                    .persist(StorageLevel.MEMORY_AND_DISK)
                )
                try:
                    invalid = (
                        F.col("score").isNull()
                        | F.isnan("score")
                        | F.col("score").isin(float("inf"), float("-inf"))
                    )
                    if (
                        scores.filter(invalid)
                        .join(model_users, "user_idx", "left_semi")
                        .limit(1)
                        .count()
                    ):
                        raise ValueError(
                            "ALS produced non-finite scores for known users/candidates"
                        )
                    partial = _top_rows(scores.filter(~invalid), k_effective)
                    merged = (
                        partial
                        if best is None
                        else _top_rows(best.unionByName(partial), k_effective)
                    )
                    previous_rdd = best_rdd
                    best, best_rdd, best_count = materialize(merged)
                    if previous_rdd is not None:
                        release(previous_rdd)
                finally:
                    scores.unpersist(blocking=True)
                stats["blocks_scored"] += 1
                stats["max_block_pairs"] = max(
                    stats["max_block_pairs"], len(user_rows) * len(item_rows)
                )
            finished.append(best_rdd)
            stats["retained_topk_rows"] += best_count
        # Each RDD contains only a user block's final top-K, never its U x I
        # scores. RDD union avoids an ever-growing nested SQL union lineage.
        flat_schema = best.schema
        flat = spark.createDataFrame(spark.sparkContext.union(finished), flat_schema)
        yield _lists(flat), diagnostics, stats
    finally:
        for rdd in reversed(owned):
            rdd.unpersist(blocking=True)
