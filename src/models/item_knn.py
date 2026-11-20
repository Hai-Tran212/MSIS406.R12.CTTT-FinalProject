"""Peer-only binary ItemKNN; labels are deliberately absent from this module.

Compute global sufficient statistics, subtract the scoring user, then truncate
neighbors per (user, source). Integer-quantized similarities make sums/order
independent of partition reduction order. Popularity fills distinct empty slots.
"""

from contextlib import contextmanager

from pyspark.sql import Window, functions as F

from common.config import load_yaml
from models.history_popularity import check_workload
from models.popularity import fit_popularity
from models.ranking import PREDICTION_SCHEMA, USER_METRIC_SCHEMA


DEFAULT_LIMITS = {
    "max_train_interactions": 100000,
    "max_scoring_pairs": 1000000,
    "max_cooccurrence_rows": 1000000,
    "max_expansion_rows": 1000000,
}
POLICIES = {
    "algorithm": "item_knn_lso_binary_cosine_popularity",
    "generation_scope": "evaluation_users",
    "interaction_signal": "binary_positive_train",
    "similarity": "denominator_regularized_cosine",
    "similarity_scope": "leave_scoring_user_out",
    "shrinkage": 10.0,
    "neighbourhood": "top_k_per_user_source_item",
    "neighbours": 50,
    "min_peer_cooccurrence": 1,
    "similarity_quantization_decimals": 9,
    "aggregation": "sum_quantized_similarity",
    "fallback": "weighted_popularity_without_duplicates",
    "score": "rank_priority",
}
TABLE_SCHEMAS = {
    "item_support": {"item_idx": "int", "support": "bigint"},
    "item_cooccurrences": {
        "source_item_idx": "int",
        "item_idx": "int",
        "cooccurrence": "bigint",
    },
    "item_scores": {"item_idx": "int", "product_id": "bigint", "score": "double"},
    "neighbors": {
        "user_idx": "int",
        "source_item_idx": "int",
        "item_idx": "int",
        "peer_cooccurrence": "bigint",
        "source_peer_support": "bigint",
        "target_peer_support": "bigint",
        "similarity_q": "bigint",
        "neighbor_rank": "int",
    },
    "recommendation_diagnostics": {
        "user_idx": "int",
        "item_idx": "int",
        "product_id": "bigint",
        "score": "double",
        "raw_score_q": "bigint",
        "origin": "string",
        "rank": "int",
    },
    "predictions": PREDICTION_SCHEMA,
    "per_user_metrics": USER_METRIC_SCHEMA,
}


def load_item_knn_config(path):
    config = load_yaml(path, ("evaluation_protocol", "popularity_config"))
    if (
        any(config.get(key) != value for key, value in POLICIES.items())
        or config.get("method_version") != "1.0.0"
        or config.get("status") not in {"pending_consumer_review", "accepted"}
        or any(
            not isinstance(config.get(k), str) or not config[k]
            for k in ("evaluation_protocol", "popularity_config")
        )
        or type(config.get("neighbours")) is not int
        or type(config.get("similarity_quantization_decimals")) is not int
    ):
        raise ValueError("unsupported ItemKNN config")
    limits = config.get("limits", {})
    if set(limits) != set(DEFAULT_LIMITS) or any(
        type(v) is not int or not 0 < v <= DEFAULT_LIMITS[k] for k, v in limits.items()
    ):
        raise ValueError("ItemKNN limits cannot exceed local caps")
    return config


def total(frame, expression):
    return int(frame.agg(F.coalesce(F.sum(expression), F.lit(0))).first()[0])


def guard_rows(value, limit, name):
    if value > limit:
        raise ValueError(f"{name} rows exceed local limit: {value} > {limit}")
    return value


def training_statistics(interactions, limits):
    """Caller validates unique positive pairs first; guard before training join."""
    binary = interactions.select("user_idx", "item_idx")
    degrees = binary.groupBy("user_idx").count()
    rows = total(degrees, F.col("count") * (F.col("count") - 1))
    guard_rows(rows, limits["max_cooccurrence_rows"], "cooccurrence")
    support = binary.groupBy("item_idx").agg(F.count("user_idx").alias("support"))
    pairs = (
        binary.select("user_idx", F.col("item_idx").alias("source_item_idx"))
        .join(binary, "user_idx")
        .filter(F.col("source_item_idx") != F.col("item_idx"))
    )
    cooccurrences = pairs.groupBy("source_item_idx", "item_idx").agg(
        F.count("user_idx").alias("cooccurrence")
    )
    return support, cooccurrences, rows


def score_statistics(
    interactions,
    catalog,
    users,
    support,
    cooccurrences,
    item_scores,
    m,
    config,
    cache=lambda x: x,
):
    """Rank from sufficient statistics, never labels or a global truncated graph."""
    history = cache(
        interactions.join(users, "user_idx").select(
            "user_idx", F.col("item_idx").alias("source_item_idx")
        )
    )
    graph_degrees = cooccurrences.groupBy("source_item_idx").count()
    expansion = total(history.join(graph_degrees, "source_item_idx"), F.col("count"))
    guard_rows(expansion, config["limits"]["max_expansion_rows"], "expansion")
    seen = history.select(
        "user_idx",
        F.col("source_item_idx").alias("item_idx"),
        F.lit(1).cast("long").alias("seen"),
    )
    expanded = (
        history.join(cooccurrences, "source_item_idx")
        .join(seen, ["user_idx", "item_idx"], "left")
        .join(
            support.select(
                F.col("item_idx").alias("source_item_idx"), F.col("support").alias("ni")
            ),
            "source_item_idx",
        )
        .join(support.select("item_idx", F.col("support").alias("nj")), "item_idx")
    )
    peers = expanded.select(
        "user_idx",
        "source_item_idx",
        "item_idx",
        (F.col("cooccurrence") - F.coalesce("seen", F.lit(0))).alias(
            "peer_cooccurrence"
        ),
        (F.col("ni") - 1).alias("source_peer_support"),
        (F.col("nj") - F.coalesce("seen", F.lit(0))).alias("target_peer_support"),
    ).filter(
        "peer_cooccurrence > 0 AND source_peer_support > 0 AND target_peer_support > 0"
    )
    similarity = F.col("peer_cooccurrence") / (
        F.sqrt(F.col("source_peer_support") * F.col("target_peer_support"))
        + config["shrinkage"]
    )
    quantized = peers.withColumn(
        "similarity_q", F.round(similarity * 10**9).cast("long")
    )
    target_order = Window.partitionBy("user_idx", "source_item_idx").orderBy(
        F.desc("similarity_q"), F.asc("product_id")
    )
    neighbors = cache(
        quantized.filter("similarity_q > 0")
        .join(catalog, "item_idx")
        .withColumn("neighbor_rank", F.row_number().over(target_order))
        .filter(F.col("neighbor_rank") <= config["neighbours"])
        .select(*TABLE_SCHEMAS["neighbors"])
    )
    sums = neighbors.groupBy("user_idx", "item_idx").agg(
        F.sum("similarity_q").alias("raw_score_q")
    )
    candidate_order = Window.partitionBy("user_idx").orderBy(
        F.desc("raw_score_q"), F.asc("product_id")
    )
    chosen_knn = cache(
        sums.join(catalog, "item_idx")
        .withColumn("local_rank", F.row_number().over(candidate_order))
        .filter(F.col("local_rank") <= m)
        .select(
            "user_idx",
            "item_idx",
            "product_id",
            "raw_score_q",
            F.lit("knn").alias("origin"),
            (2 * m - F.col("local_rank") + 1).cast("double").alias("score"),
        )
    )
    pop_order = Window.orderBy(F.desc("score"), F.asc("product_id"))
    top = item_scores.withColumn("pop_rank", F.row_number().over(pop_order)).filter(
        F.col("pop_rank") <= m
    )
    fallback = (
        users.crossJoin(F.broadcast(top))
        .join(
            chosen_knn.select("user_idx", "item_idx"),
            ["user_idx", "item_idx"],
            "left_anti",
        )
        .select(
            "user_idx",
            "item_idx",
            "product_id",
            F.lit(0).cast("long").alias("raw_score_q"),
            F.lit("popularity").alias("origin"),
            (m - F.col("pop_rank") + 1).cast("double").alias("score"),
        )
    )
    order = Window.partitionBy("user_idx").orderBy(F.desc("score"), F.asc("product_id"))
    diagnostics = cache(
        chosen_knn.unionByName(fallback)
        .withColumn("rank", F.row_number().over(order))
        .filter(F.col("rank") <= m)
        .select(*TABLE_SCHEMAS["recommendation_diagnostics"])
    )
    ranked = diagnostics.groupBy("user_idx").agg(
        F.sort_array(F.collect_list(F.struct("rank", "item_idx", "score"))).alias(
            "ranked"
        )
    )
    predictions = ranked.select(
        "user_idx",
        F.transform(
            "ranked",
            lambda r: F.struct(r.item_idx.alias("item_idx"), r.score.alias("score")),
        ).alias("recommendations"),
    )
    return {
        "neighbors": neighbors,
        "recommendation_diagnostics": diagnostics,
        "predictions": cache(predictions),
    }, expansion


@contextmanager
def fit_item_knn(interactions, catalog, users, k, config):
    cached = []

    def cache(frame):
        cached.append(frame.persist())
        return cached[-1]

    try:
        m = check_workload(
            interactions.count(), users.count(), catalog.count(), k, config["limits"]
        )
        # Reuse the owner validation of unique positive train pairs/catalog/users.
        scores, _ = fit_popularity(interactions, catalog, users, k)
        scores = cache(scores)
        support, cooccurrences, rows = training_statistics(
            interactions, config["limits"]
        )
        support, cooccurrences = cache(support), cache(cooccurrences)
        frames, expansion = score_statistics(
            interactions,
            catalog,
            users,
            support,
            cooccurrences,
            scores,
            m,
            config,
            cache,
        )
        frames.update(
            item_support=support, item_cooccurrences=cooccurrences, item_scores=scores
        )
        yield frames, {"cooccurrence_rows": rows, "expansion_rows": expansion}
    finally:
        for frame in reversed(cached):
            frame.unpersist()
