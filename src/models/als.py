"""Fit implicit ALS and rank a bounded, complete train candidate catalog.

Intuition: weighted activity is confidence in a positive preference, not a star
rating or purchase probability. ALS learns user/item vectors; their dot product
is a ranking score. Labels never enter fitting or candidate generation.

Schema: train pairs (user_idx int, item_idx int, preference double), raw product
mapping (item_idx int, product_id BIGINT), and requested users (user_idx int).
Output uses the shared recommendations array<struct<item_idx:int,score:double>>.

Pipeline: validate bounded train pairs -> fit a fixed seeded implicit model ->
verify factors -> score bounded users x catalog -> rank by score/raw product ID.
Exact local scoring preserves ties at the K boundary; it is not a scale strategy.
"""

import math

from pyspark.ml.recommendation import ALS
from pyspark.sql import Window, functions as F
from common.config import load_yaml

from models.preparation import OUTPUT_SCHEMAS
from models.ranking import (
    check_rows,
    check_schema,
    check_unique,
    effective_k,
    validate_catalog,
    validate_users,
)


def validate_als_config(config):
    """Require explicit parameters/limits so Spark defaults cannot change the run."""
    if (
        config.get("algorithm") != "implicit_als"
        or not isinstance(config.get("baseline_version"), str)
        or not config["baseline_version"].strip()
        or config.get("status") not in {"pending_consumer_review", "accepted"}
        or any(
            not isinstance(config.get(key), str) or not config[key]
            for key in ("evaluation_protocol", "popularity_config")
        )
    ):
        raise ValueError("unsupported ALS baseline config")
    params = config["parameters"]
    integer_keys = ("rank", "maxIter", "numUserBlocks", "numItemBlocks")
    fixed = {
        "implicitPrefs": True,
        "nonnegative": False,
        "coldStartStrategy": "nan",
        "checkpointInterval": -1,
    }
    if set(params) != set(integer_keys) | set(fixed) | {"seed", "alpha", "regParam"}:
        raise ValueError("ALS parameters must be explicit and supported")
    for key in integer_keys:
        if type(params[key]) is not int or params[key] < 1:
            raise ValueError(f"ALS {key} must be a positive integer")
    if type(params["seed"]) is not int or not 0 <= params["seed"] < 2**63:
        raise ValueError("ALS seed must be a nonnegative signed-long integer")
    for key in ("alpha", "regParam"):
        value = params[key]
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"ALS {key} must be finite and positive")
    if any(
        type(params[key]) is not type(value) or params[key] != value
        for key, value in fixed.items()
    ):
        raise ValueError("ALS implicit/cold-start policy differs from this baseline")
    limits = config["limits"]
    if set(limits) != {"max_train_interactions", "max_scoring_pairs"} or any(
        type(value) is not int or value < 1 for value in limits.values()
    ):
        raise ValueError("ALS local limits must be positive integers")


def load_als_config(path):
    config = load_yaml(path, ("evaluation_protocol", "popularity_config"))
    validate_als_config(config)
    return config


def validate_model(model, users, catalog):
    """Preserve train entities; invalid factors must not silently remove candidates."""
    if (model.getUserCol(), model.getItemCol(), model.getPredictionCol()) != (
        "user_idx",
        "item_idx",
        "prediction",
    ) or model.getColdStartStrategy() != "nan":
        raise ValueError("ALS model columns/cold-start policy differ from the baseline")
    for factors, ids, key in (
        (model.userFactors, users, "user_idx"),
        (model.itemFactors, catalog, "item_idx"),
    ):
        check_schema(factors, {"id": "int", "features": "array<float>"}, "ALS factors")
        check_unique(factors, ["id"], "ALS factors")
        check_rows(
            factors,
            F.col("features").isNull()
            | (F.size("features") != model.rank)
            | F.exists(
                "features",
                lambda value: value.isNull()
                | F.isnan(value)
                | value.isin(float("inf"), float("-inf")),
            ),
            "ALS factors must contain finite vectors of the configured rank",
        )
        actual, expected = factors.select(F.col("id").alias(key)), ids.select(key)
        if (
            actual.exceptAll(expected)
            .unionByName(expected.exceptAll(actual))
            .limit(1)
            .count()
        ):
            raise ValueError("ALS factor IDs differ from the frozen train entities")


def fit_als(interactions, catalog, config):
    """Fit only positive train pairs; fail before ALS on invalid or excessive inputs."""
    validate_als_config(config)
    check_schema(interactions, OUTPUT_SCHEMAS["train_interactions"], "ALS interactions")
    count = interactions.limit(config["limits"]["max_train_interactions"] + 1).count()
    if not count or count > config["limits"]["max_train_interactions"]:
        raise ValueError("ALS train count is empty or exceeds the local limit")
    check_unique(interactions, ["user_idx", "item_idx"], "ALS interactions")
    # Spark ALS stores ratings as float even though preparation preserves doubles.
    rating = F.col("preference").cast("float")
    check_rows(
        interactions,
        F.col("user_idx").isNull()
        | (F.col("user_idx") < 0)
        | F.col("item_idx").isNull()
        | (F.col("item_idx") < 0)
        | rating.isNull()
        | F.isnan(rating)
        | rating.isin(float("inf"), float("-inf"))
        | (rating <= 0),
        "ALS preferences must be positive finite float-compatible values",
    )
    validate_catalog(catalog)
    items = interactions.select("item_idx").distinct()
    expected = catalog.select("item_idx")
    if (
        items.exceptAll(expected)
        .unionByName(expected.exceptAll(items))
        .limit(1)
        .count()
    ):
        raise ValueError("ALS train items differ from the frozen catalog")
    params = config["parameters"]
    # An immutable input plus explicit partitioning/order removes accidental
    # sampling/order dependence. A seed still does not promise bitwise refits.
    ordered = interactions.repartition(
        params["numUserBlocks"], "user_idx"
    ).sortWithinPartitions("user_idx", "item_idx")
    # Positive ratings imply preference 1; their magnitude controls confidence.
    # ALS alternates user/item factor updates under the declared regularization.
    model = ALS(
        userCol="user_idx", itemCol="item_idx", ratingCol="preference", **params
    ).fit(ordered)
    validate_model(model, interactions.select("user_idx").distinct(), catalog)
    return model


def recommend_als(model, users, catalog, k, max_scoring_pairs):
    """Return ranked lists and cold-user diagnostics without changing evaluation users.

    A cold requested user has no prediction row, so the shared evaluator retains
    that user's zero contribution. Non-finite scores for known users are errors.
    Score the whole permitted catalog before limiting K: sorting an already
    truncated ALS recommendation list cannot resolve ties across its boundary.
    """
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
    # Keep scoring inputs independent of model factors. Feeding their lineage
    # back into ALSModel.transform causes ambiguous self-joins after model load.
    pairs = users.crossJoin(catalog)
    scores = model.transform(pairs).select(
        "user_idx",
        "item_idx",
        "product_id",
        F.col("prediction").cast("double").alias("score"),
    )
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
        raise ValueError("ALS produced non-finite scores for known users/candidates")
    scores = scores.filter(
        ~invalid
    )  # Cold rows are absent; evaluation users stay fixed.
    window = Window.partitionBy("user_idx").orderBy(
        F.desc("score"), F.asc("product_id")
    )
    top = scores.withColumn("rank", F.row_number().over(window)).filter(
        F.col("rank") <= k_effective
    )
    lists = top.groupBy("user_idx").agg(
        F.sort_array(F.collect_list(F.struct("rank", "item_idx", "score"))).alias(
            "ranked"
        )
    )
    predictions = lists.select(
        "user_idx",
        F.transform(
            "ranked",
            lambda row: F.struct(
                row.item_idx.alias("item_idx"), row.score.alias("score")
            ),
        ).alias("recommendations"),
    )
    return predictions, {
        "requested_users": requested,
        "cold_generation_users": cold_users,
        "scored_pairs": requested * candidates,
    }


def validate_model_readback(original, restored, users, catalog):
    """Serialization must preserve factor values exactly; refits need not do so."""
    validate_model(restored, users, catalog)
    if restored.rank != original.rank or restored.uid != original.uid:
        raise ValueError("ALS model read-back identity/rank differs")
    for before, after in (
        (original.userFactors, restored.userFactors),
        (original.itemFactors, restored.itemFactors),
    ):
        if before.count() != after.count() or before.exceptAll(after).limit(1).count():
            raise ValueError("ALS model factor read-back differs")
