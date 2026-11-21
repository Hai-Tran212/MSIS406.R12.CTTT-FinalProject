"""Bounded persisted-output analysis, conditional on a fixed development cohort.

Spark reads artifacts; only the bounded evaluation population, its history and
ranked top-K outputs reach Python. No training, tuning or cohort selection.
"""

import argparse
from itertools import combinations
import math
import random

from common.spark import create_local_spark
from common.storage import file_reference, read_json, write_json
from models.run_als import validate_als_manifest
from models.run_history_popularity import validate_history_manifest
from models.run_item_knn import validate_item_knn_manifest


def percentile(values, p):
    ordered = sorted(values)
    index = (len(ordered) - 1) * p
    low = int(index)
    return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (
        index - low
    )


def descriptive_analysis(
    predictions,
    labels,
    histories,
    catalog_count,
    k=10,
    bootstrap_samples=10000,
    seed=42,
):
    users = sorted(labels)
    if not users or len(users) > 1000 or bootstrap_samples != 10000 or k != 10:
        raise ValueError("analysis requires 1..1000 frozen users, K=10 and B=10000")
    per_user, reports, outcomes = {}, {}, {}
    seen_labels = sum(len(set(labels[u]) & histories.get(u, set())) for u in users)
    total_labels = sum(len(labels[u]) for u in users)
    for method, lists in predictions.items():
        if set(lists) != set(users):
            raise ValueError("prediction users differ from frozen population")
        per_user[method] = {}
        seen_hits = unseen_hits = 0
        covered = set()
        for u in users:
            ranked = lists[u]
            if len(ranked) != min(k, catalog_count) or len(set(ranked)) != len(ranked):
                raise ValueError("ranked lists must be complete and unique")
            hits = 0
            numerator = 0.0
            for rank, item in enumerate(ranked, 1):
                if item in labels[u]:
                    hits += 1
                    numerator += hits / rank
                    if item in histories.get(u, set()):
                        seen_hits += 1
                    else:
                        unseen_hits += 1
            per_user[method][u] = {
                "ap_at_k": numerator / min(k, len(labels[u])),
                "recall_at_k": hits / len(labels[u]),
                "hits": hits,
            }
            covered.update(ranked)
        reports[method] = {
            "map_at_k": sum(x["ap_at_k"] for x in per_user[method].values())
            / len(users),
            "recall_at_k": sum(x["recall_at_k"] for x in per_user[method].values())
            / len(users),
            "catalog_coverage_at_k": len(covered) / catalog_count,
        }
        outcomes[method] = {
            "seen_label_hits": seen_hits,
            "unseen_label_hits": unseen_hits,
            "recovered_label_pairs": seen_hits + unseen_hits,
            "users_with_hits": sum(x["hits"] > 0 for x in per_user[method].values()),
            "distinct_recommended_items": len(covered),
        }
    # Common random indices for every pair and both metrics.
    rng = random.Random(seed)
    resamples = [
        [rng.randrange(len(users)) for _ in users] for _ in range(bootstrap_samples)
    ]
    comparisons = []
    for a, b in combinations(predictions, 2):
        overlap = [
            len(set(predictions[a][u]) & set(predictions[b][u]))
            / len(set(predictions[a][u]) | set(predictions[b][u]))
            for u in users
        ]
        differences = {}
        for metric in ("ap_at_k", "recall_at_k"):
            delta = [per_user[a][u][metric] - per_user[b][u][metric] for u in users]
            samples = [
                sum(delta[i] for i in indices) / len(users) for indices in resamples
            ]
            differences[metric] = {
                "a_minus_b": sum(delta) / len(users),
                "percentile_95_ci": [
                    percentile(samples, 0.025),
                    percentile(samples, 0.975),
                ],
            }
        comparisons.append(
            {
                "a": a,
                "b": b,
                "mean_top_k_jaccard": sum(overlap) / len(users),
                "differences": differences,
            }
        )
    return {
        "metrics": reports,
        "outcomes": outcomes,
        "per_user": per_user,
        "seen_label_pairs": seen_labels,
        "unseen_label_pairs": total_labels - seen_labels,
        "evaluation_users": len(users),
        "comparisons": comparisons,
        "bootstrap": {
            "samples": bootstrap_samples,
            "seed": seed,
            "resampling_unit": "user",
            "common_resamples": True,
            "conditional_on_selected_cohort_and_fitted_models": True,
            "multiplicity_correction": None,
        },
    }


def analyze(spark, baseline_path, history_path, knn_path):
    baseline, history, knn = [
        read_json(p) for p in (baseline_path, history_path, knn_path)
    ]
    validate_als_manifest(baseline)
    validate_history_manifest(history)
    validate_item_knn_manifest(knn)
    preparation = baseline["input_manifests"][0]
    if any(
        m["input_manifests"][0] != preparation or m["protocol"] != baseline["protocol"]
        for m in (history, knn)
    ):
        raise ValueError("methods must share the identical preparation and protocol")
    prep = read_json(preparation["uri"])
    n = prep["counts"]["evaluation_users"]
    if not 0 < n <= 1000:
        raise ValueError("bounded analysis user cap exceeded")
    users = spark.read.parquet(prep["outputs"]["evaluation_users"]["uri"])
    label_frame = spark.read.parquet(prep["outputs"]["development_labels"]["uri"])
    labels = {r.user_idx: set(r.relevant) for r in label_frame.collect()}
    if len(labels) != n or set(labels) != {r.user_idx for r in users.collect()}:
        raise ValueError("labels differ from frozen population")
    histories = {}
    for row in (
        spark.read.parquet(prep["outputs"]["train_interactions"]["uri"])
        .join(users, "user_idx")
        .collect()
    ):
        histories.setdefault(row.user_idx, set()).add(row.item_idx)
    tables = {
        "als": (baseline, "als_"),
        "popularity": (baseline, "popularity_"),
        "history_popularity": (history, ""),
        "item_knn": (knn, ""),
    }
    predictions = {}
    saved = {}
    for method, (manifest, prefix) in tables.items():
        predictions[method] = {
            r.user_idx: [x.item_idx for x in r.recommendations]
            for r in spark.read.parquet(
                manifest["outputs"][prefix + "predictions"]["uri"]
            ).collect()
        }
        saved[method] = {
            r.user_idx: r.asDict()
            for r in spark.read.parquet(
                manifest["outputs"][prefix + "per_user_metrics"]["uri"]
            ).collect()
        }
    result = descriptive_analysis(
        predictions, labels, histories, prep["counts"]["train_items"]
    )
    baseline_report = read_json(baseline["metrics"]["uri"])
    official = {
        "als": baseline_report["als"],
        "popularity": baseline_report["popularity"],
        "history_popularity": read_json(history["metrics"]["uri"]),
        "item_knn": read_json(knn["metrics"]["uri"]),
    }
    for method, report in result["metrics"].items():
        for key, value in report.items():
            if not math.isclose(value, official[method][key], rel_tol=0, abs_tol=1e-12):
                raise ValueError(f"official metric differs: {method}/{key}")
        if set(saved[method]) != set(labels):
            raise ValueError("persisted per-user population mismatch")
        for u, values in result["per_user"][method].items():
            if any(
                not math.isclose(v, saved[method][u][k], rel_tol=0, abs_tol=1e-12)
                for k, v in values.items()
            ):
                raise ValueError("persisted per-user metrics differ")
    attribution = {
        "knn": {"entries": 0, "hits": 0},
        "popularity": {"entries": 0, "hits": 0},
    }
    for r in spark.read.parquet(
        knn["outputs"]["recommendation_diagnostics"]["uri"]
    ).collect():
        attribution[r.origin]["entries"] += 1
        attribution[r.origin]["hits"] += int(r.item_idx in labels[r.user_idx])
    examples = []
    product_ids = {
        r.item_idx: r.product_id
        for r in spark.read.parquet(prep["outputs"]["item_mapping"]["uri"]).collect()
    }
    # Illustrations, not a representative subsample: first three sorted IDs in
    # each ItemKNN hit/no-hit stratum. The JSON retains metrics for every user.
    example_users = []
    for has_hit in (True, False):
        example_users.extend(
            [
                u
                for u in sorted(labels)
                if (result["per_user"]["item_knn"][u]["hits"] > 0) == has_hit
            ][:3]
        )
    for u in example_users:
        examples.append(
            {
                "user_idx": u,
                "label_product_ids": sorted(product_ids[i] for i in labels[u]),
                "methods": {
                    m: [
                        {
                            "product_id": product_ids[i],
                            "hit": i in labels[u],
                            "seen": i in histories.get(u, set()),
                        }
                        for i in p[u]
                    ]
                    for m, p in predictions.items()
                },
            }
        )
    result.update(
        status="passed",
        kind="persisted_four_method_development_analysis",
        official_metrics=official,
        item_knn_attribution=attribution,
        examples=examples,
        manifests=[file_reference(p) for p in (baseline_path, history_path, knn_path)],
        preparation=preparation,
        final_test_data_read=False,
        independent_consumer_replay=False,
        example_selection=(
            "first three sorted user IDs per ItemKNN hit/no-hit stratum; "
            "illustrative only"
        ),
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("baseline-manifest", "history-manifest", "knn-manifest", "output"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    spark = create_local_spark("four-method-persisted-analysis")
    try:
        spark.sparkContext.setLogLevel("WARN")
        result = analyze(
            spark, args.baseline_manifest, args.history_manifest, args.knn_manifest
        )
        write_json(args.output, result)
        print("PASS: four-method persisted analysis")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
