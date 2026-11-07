"""Translate one frozen experiment into a raw-ID handoff for serving.

Intuition: indexed IDs identify factor rows, not real customers or products.
Join the exact train mappings without changing recommendation order or silently
losing users. A global popularity fallback belongs to the same model version.

Schema: inputs are indexed ALS/popularity predictions and train ID mappings.
top_k_serving has user_id BIGINT, model_version string, k_requested/effective int,
and recommendations array<struct<product_id:bigint,rank:int,score:double>>.
popularity_fallback has the same fields except user_id: one row per version.

Pipeline: validate mappings/population/lists -> translate raw IDs -> stamp one
version -> validate the consumer tables. No fitting, label joins or activation.
"""

from pathlib import Path
import re

from pyspark.sql import Window, functions as F
import yaml

from models.preparation import OUTPUT_SCHEMAS
from models.ranking import (
    check_rows,
    check_schema,
    check_unique,
    effective_k,
    validate_catalog,
    validate_predictions,
    validate_users,
)


RAW_RECOMMENDATIONS = "array<struct<product_id:bigint,rank:int,score:double>>"
FALLBACK_SCHEMA = {
    "model_version": "string",
    "k_requested": "int",
    "k_effective": "int",
    "recommendations": RAW_RECOMMENDATIONS,
}
TABLE_SCHEMAS = {
    "top_k_serving": {"user_id": "bigint", **FALLBACK_SCHEMA},
    "popularity_fallback": FALLBACK_SCHEMA,
}


def load_export_config(path):
    config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    policies = {
        "source_stage": "als_development",
        "primary_model": "als",
        "fallback_model": "weighted_popularity",
        "generation_users": "all_train_users",
        "incomplete_predictions": "fail_export",
        "owner": "M2",
        "consumer": "M3",
    }
    if (
        any(config.get(key) != value for key, value in policies.items())
        or config.get("status") != "pending_consumer_review"
        or not isinstance(config.get("export_contract_version"), str)
        or not config["export_contract_version"].strip()
        or not isinstance(config.get("evaluation_protocol"), str)
        or not config["evaluation_protocol"]
    ):
        raise ValueError("unsupported development serving export config")
    return config


def validate_serving_tables(tables, model_version, k, candidate_count):
    """Consumer checks require no indexed IDs or training-label access.

    Array position is rank. Require full effective-K lists, finite scores, unique
    positive raw products and score/raw-ID order. Negative ALS scores are valid;
    they are ranking scores, not purchase probabilities.
    """
    if not isinstance(model_version, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]*", model_version
    ):
        raise ValueError("invalid model_version")
    if type(candidate_count) is not int or candidate_count < 1:
        raise ValueError("candidate_count must be a positive integer")
    k_effective = effective_k(k, candidate_count)
    if set(tables) != set(TABLE_SCHEMAS):
        raise ValueError("both serving and global fallback tables are required")
    for name, frame in tables.items():
        check_schema(frame, TABLE_SCHEMAS[name], name)
        key = "user_id" if name == "top_k_serving" else "model_version"
        check_unique(frame, [key], name)
        bad_entry = F.exists(
            "recommendations",
            lambda entry: entry.isNull()
            | entry.product_id.isNull()
            | (entry.product_id <= 0)
            | entry.score.isNull()
            | F.isnan(entry.score)
            | entry.score.isin(float("inf"), float("-inf")),
        )
        products = F.transform("recommendations", lambda entry: entry.product_id)
        ranks = F.transform("recommendations", lambda entry: entry["rank"])
        bad = (
            F.col("model_version").isNull()
            | (F.col("model_version") != model_version)
            | F.col("k_requested").isNull()
            | (F.col("k_requested") != k)
            | F.col("k_effective").isNull()
            | (F.col("k_effective") != k_effective)
            | F.col("recommendations").isNull()
            | (F.size("recommendations") != k_effective)
            | (F.size(F.array_distinct(products)) != k_effective)
            | (ranks != F.sequence(F.lit(1), F.lit(k_effective)))
            | F.exists("recommendations", lambda entry: entry["rank"].isNull())
            | bad_entry
        )
        if name == "top_k_serving":
            bad = bad | F.col("user_id").isNull() | (F.col("user_id") <= 0)
        check_rows(frame, bad, f"{name}: invalid raw IDs, ranks, scores, K or version")
        entries = frame.select(
            key, F.posexplode("recommendations").alias("position", "entry")
        ).select(key, "position", "entry.*")
        window = Window.partitionBy(key).orderBy("position")
        ordered = entries.withColumn("previous_score", F.lag("score").over(window))
        ordered = ordered.withColumn(
            "previous_product", F.lag("product_id").over(window)
        )
        check_rows(
            ordered,
            (F.col("score") > F.col("previous_score"))
            | (
                (F.col("score") == F.col("previous_score"))
                & (F.col("product_id") < F.col("previous_product"))
            ),
            f"{name}: incorrect score/raw-product ranking order",
        )
    counts = {
        "served_users": tables["top_k_serving"].count(),
        "fallback_versions": tables["popularity_fallback"].count(),
    }
    if not counts["served_users"] or counts["fallback_versions"] != 1:
        raise ValueError(
            "serving users must be nonempty with exactly one global fallback"
        )
    return counts


def _raw_arrays(predictions, catalog, keys):
    """Sort explicit positions after collect_list: a join must not reorder ranks."""
    entries = (
        predictions.select(
            *keys, F.posexplode("recommendations").alias("position", "entry")
        )
        .select(*keys, "position", "entry.*")
        .join(catalog, "item_idx")
    )
    grouped = entries.groupBy(*keys).agg(
        F.sort_array(
            F.collect_list(
                F.struct((F.col("position") + 1).alias("rank"), "product_id", "score")
            )
        ).alias("ordered")
    )
    return grouped.select(
        *keys,
        F.transform(
            "ordered",
            lambda entry: F.struct(
                entry.product_id.alias("product_id"),
                entry["rank"].alias("rank"),
                entry.score.alias("score"),
            ),
        ).alias("recommendations"),
    )


def build_serving_tables(primary, popularity, user_mapping, catalog, k, model_version):
    """Export all train users; incomplete model lists fail instead of being padded.

    Missing/unknown mapping keys and duplicate mappings fail before inner joins.
    The standalone fallback is available for M3's future cold-user serving path;
    it does not hide incomplete primary predictions during producer validation.
    """
    candidates = validate_catalog(catalog)
    k_effective = effective_k(k, candidates)
    check_schema(user_mapping, OUTPUT_SCHEMAS["user_mapping"], "user mapping")
    users = user_mapping.select("user_idx")
    validate_users(users)
    check_unique(user_mapping, ["user_id"], "user mapping")
    check_rows(
        user_mapping,
        F.col("user_id").isNull() | (F.col("user_id") <= 0),
        "user mapping: invalid raw IDs",
    )
    for name, frame in (("primary", primary), ("popularity", popularity)):
        validate_predictions(frame, catalog, k_effective)
        actual = frame.select("user_idx")
        if (
            actual.exceptAll(users)
            .unionByName(users.exceptAll(actual))
            .limit(1)
            .count()
        ):
            raise ValueError(f"{name}: predictions must cover exactly all train users")
        check_rows(
            frame,
            F.size("recommendations") != k_effective,
            f"{name}: incomplete effective-K predictions",
        )
    global_list = popularity.select("recommendations").distinct()
    if global_list.count() != 1:
        raise ValueError(
            "popularity fallback must be identical across generation users"
        )
    tables = {
        "top_k_serving": _raw_arrays(primary, catalog, ["user_idx"])
        .join(user_mapping, "user_idx")
        .select("user_id", "recommendations"),
        "popularity_fallback": _raw_arrays(global_list, catalog, []),
    }
    tables = {
        name: frame.withColumn("model_version", F.lit(model_version))
        .withColumn("k_requested", F.lit(k))
        .withColumn("k_effective", F.lit(k_effective))
        .select(*TABLE_SCHEMAS[name])
        for name, frame in tables.items()
    }
    validate_serving_tables(tables, model_version, k, candidates)
    return tables
