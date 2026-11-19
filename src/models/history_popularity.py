"""Prioritize weighted train history, then fill distinct slots from popularity.

Only prepared positive train interactions enter ranking. Labels never do.
For effective K=m, history rank r gets score 2*m-r+1; global popularity rank
r gets m-r+1. Scores encode priority, not preference magnitude or probability.
Taking the global top m is enough: a history of h<m items removes at most h
of those items, leaving at least m-h fallback items. No user x catalog join.
"""

from pyspark.sql import Window, functions as F

from common.config import load_yaml
from models.popularity import fit_popularity
from models.ranking import effective_k, validate_catalog, validate_users


DEFAULT_LIMITS = {"max_train_interactions": 100000, "max_scoring_pairs": 1000000}


def load_history_config(path):
    config = load_yaml(path, ("evaluation_protocol", "popularity_config"))
    policies = {
        "algorithm": "weighted_user_history_popularity",
        "generation_scope": "evaluation_users",
        "history_order": "preference_desc_product_id_asc",
        "fallback": "weighted_popularity_without_duplicates",
        "score": "rank_priority",
    }
    if any(config.get(key) != value for key, value in policies.items()) or (
        not isinstance(config.get("method_version"), str)
        or not config["method_version"].strip()
        or config.get("status") not in {"pending_consumer_review", "accepted"}
        or any(
            not isinstance(config.get(key), str) or not config[key]
            for key in ("evaluation_protocol", "popularity_config")
        )
    ):
        raise ValueError("unsupported history/popularity config")
    limits = config.get("limits", {})
    if set(limits) != set(DEFAULT_LIMITS) or any(
        type(value) is not int or not 0 < value <= DEFAULT_LIMITS[key]
        for key, value in limits.items()
    ):
        raise ValueError("history/popularity limits cannot exceed the local caps")
    return config


def check_workload(train_interactions, requested_users, candidate_items, k, limits):
    """Keep the existing conservative pair cap without claiming exhaustive work."""
    if any(
        type(value) is not int or value < 1
        for value in (train_interactions, requested_users, candidate_items)
    ):
        raise ValueError("history/popularity requires nonempty train/users/catalog")
    m = effective_k(k, candidate_items)
    if train_interactions > limits["max_train_interactions"]:
        raise ValueError("train interactions exceed the local limit")
    if requested_users * candidate_items > limits["max_scoring_pairs"]:
        raise ValueError("candidate pairs exceed the conservative local limit")
    return m


def fit_history_popularity(interactions, catalog, users, k, limits=None):
    limits = DEFAULT_LIMITS if limits is None else limits
    m = check_workload(
        interactions.count(),
        validate_users(users),
        validate_catalog(catalog),
        k,
        limits,
    )
    # Existing popularity owns train-pair, preference and catalog validation.
    scores, popular = fit_popularity(interactions, catalog, users, k)
    order = Window.partitionBy("user_idx").orderBy(
        F.desc("preference"), F.asc("product_id")
    )
    history = (
        interactions.join(users, "user_idx", "inner")
        .join(catalog, "item_idx", "inner")
        .withColumn("rank", F.row_number().over(order))
        .filter(F.col("rank") <= m)
        .select(
            "user_idx",
            "item_idx",
            "product_id",
            (2 * m - F.col("rank") + 1).cast("double").alias("score"),
        )
    )
    fallback = (
        popular.select(
            "user_idx", F.posexplode("recommendations").alias("position", "entry")
        )
        .select(
            "user_idx",
            F.col("entry.item_idx").alias("item_idx"),
            (m - F.col("position")).cast("double").alias("score"),
        )
        .join(
            history.select("user_idx", "item_idx"),
            ["user_idx", "item_idx"],
            "left_anti",
        )
        .join(catalog, "item_idx")
        .select(history.columns)
    )
    priority = Window.partitionBy("user_idx").orderBy(
        F.desc("score"), F.asc("product_id")
    )
    chosen = (
        history.unionByName(fallback)
        .withColumn("rank", F.row_number().over(priority))
        .filter(F.col("rank") <= m)
    )
    ordered = chosen.groupBy("user_idx").agg(
        F.sort_array(F.collect_list(F.struct("rank", "item_idx", "score"))).alias(
            "ranked"
        )
    )
    predictions = ordered.select(
        "user_idx",
        F.transform(
            "ranked",
            lambda row: F.struct(
                row.item_idx.alias("item_idx"), row.score.alias("score")
            ),
        ).alias("recommendations"),
    )
    return scores, predictions
