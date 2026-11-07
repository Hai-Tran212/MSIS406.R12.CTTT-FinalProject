"""Build a train-only weighted-popularity baseline without user-item expansion.

Intuition: the simplest competitor gives every requested user the same popular
items. Summing the prepared preferences reuses the agreed event weights; neither
labels nor holdout events are inputs to fitting this model.

Schema: train_interactions(user_idx int, item_idx int, preference double), the
candidate mapping(product_id BIGINT, item_idx int), and requested users(user_idx
int). Return item scores and one ordered recommendation array per requested user.

Pipeline: validate train pairs -> sum per item -> check scores/catalog -> select
global top-K -> broadcast that single bounded list to the requested users.
"""

from pathlib import Path

from pyspark.sql import functions as F
import yaml

from models.preparation import OUTPUT_SCHEMAS
from models.ranking import (
    check_rows,
    check_schema,
    check_unique,
    effective_k,
    validate_catalog,
    validate_users,
)


def load_popularity_config(path):
    config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if (
        config.get("algorithm") != "weighted_popularity"
        or config.get("score") != "sum_train_preference"
        or not isinstance(config.get("baseline_version"), str)
        or not config["baseline_version"].strip()
        or config.get("status") not in {"pending_consumer_review", "accepted"}
        or not isinstance(config.get("evaluation_protocol"), str)
    ):
        raise ValueError("unsupported popularity config")
    return config


def fit_popularity(interactions, catalog, users, k):
    """Use raw product IDs for tie-breaking; indexed IDs are internal identifiers."""
    candidate_count = validate_catalog(catalog)
    k_effective = effective_k(k, candidate_count)
    validate_users(users)
    check_schema(interactions, OUTPUT_SCHEMAS["train_interactions"], "interactions")
    check_unique(interactions, ["user_idx", "item_idx"], "interactions")
    check_rows(
        interactions,
        F.col("user_idx").isNull()
        | (F.col("user_idx") < 0)
        | F.col("item_idx").isNull()
        | F.col("preference").isNull()
        | F.isnan("preference")
        | F.col("preference").isin(float("inf"), float("-inf"))
        | (F.col("preference") <= 0),
        "interactions: preferences must be finite and positive with valid IDs",
    )
    scores = interactions.groupBy("item_idx").agg(F.sum("preference").alias("score"))
    scores = scores.join(catalog, "item_idx", "full").select(
        "item_idx", "product_id", "score"
    )
    # A full join exposes both unknown interaction items and unused candidates.
    # Reject overflow rather than dropping the item and changing the catalog.
    check_rows(
        scores,
        F.col("product_id").isNull()
        | F.col("score").isNull()
        | F.isnan("score")
        | F.col("score").isin(float("inf"), float("-inf"))
        | (F.col("score") <= 0),
        "popularity: invalid aggregated score or train/catalog mismatch",
    )
    top = scores.orderBy(F.desc("score"), F.asc("product_id")).limit(k_effective)
    # collect_list has no ordering guarantee. Sort a struct with explicit keys;
    # negate score to express descending score and ascending raw ID together.
    ranked = top.agg(
        F.sort_array(
            F.collect_list(
                F.struct(
                    (-F.col("score")).alias("negative_score"),
                    "product_id",
                    "item_idx",
                    "score",
                )
            )
        ).alias("ranked")
    )
    top_list = ranked.select(
        F.transform(
            "ranked",
            lambda row: F.struct(
                row.item_idx.alias("item_idx"), row.score.alias("score")
            ),
        ).alias("recommendations")
    )
    predictions = users.crossJoin(F.broadcast(top_list))
    return scores, predictions
