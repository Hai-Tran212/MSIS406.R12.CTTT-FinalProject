"""Create M3 consumer evidence from one completed development comparison.

The review is deliberately downstream of model fitting. It validates the
producer receipt, checks that ALS and popularity use the same evaluation scope,
read-backs both prediction tables, converts a bounded set of examples to raw
IDs, and writes an immutable review packet for the report.
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
from typing import Iterable

from common.spark import create_local_spark
from common.storage import file_reference, read_json, write_json


SCOPE_FIELDS = (
    "k_requested",
    "k_effective",
    "candidate_items",
    "generated_users",
    "evaluation_users",
    "missing_prediction_users",
)
COMPARABLE_SCOPE_FIELDS = (
    "k_requested",
    "k_effective",
    "candidate_items",
    "evaluation_users",
)
METRIC_FIELDS = ("map_at_k", "recall_at_k", "catalog_coverage_at_k")
PREDICTION_NAMES = ("als_predictions", "popularity_predictions")
PER_USER_NAMES = ("als_per_user_metrics", "popularity_per_user_metrics")
GENERATION_SCOPES = {"all_train_users", "evaluation_users"}


def _workspace_path(uri: str | Path, workspace_root: Path | None = None) -> Path:
    """Resolve a container URI while keeping relative artifact paths portable."""
    path = Path(uri)
    if path.is_absolute() and path.parts[:2] == ("/", "workspace"):
        if workspace_root is not None:
            return workspace_root / Path(*path.parts[2:])
        return Path(*path.parts[2:])
    return path


def _receiver_root(manifest_path: str | Path) -> Path:
    """Return the archive root represented by a received manifest path."""
    path = Path(manifest_path)
    parts = list(path.parts)
    if "receiver" not in parts:
        return Path("/workspace")
    index = parts.index("receiver")
    return Path("/workspace", *parts[: index + 1])


def validate_comparison_manifest(manifest: dict) -> None:
    """Validate the consumer-visible identity and output declarations."""
    if (
        manifest.get("status") != "completed"
        or manifest.get("stage") != "als_development"
        or manifest.get("mode") != "development"
        or manifest.get("final_test_data_read") is not False
    ):
        raise ValueError("comparison manifest is not a completed development run")
    if not manifest.get("code_sha") or not manifest.get("protocol_version"):
        raise ValueError("comparison manifest is missing code/protocol identity")
    generation_scope = manifest.get("generation_scope", "all_train_users")
    if generation_scope not in GENERATION_SCOPES:
        raise ValueError("comparison manifest has an unsupported generation scope")
    if "generation_scope" in manifest and manifest["generation_scope"] is None:
        raise ValueError("comparison manifest generation scope must not be null")
    if len(manifest.get("input_manifests", [])) != 1:
        raise ValueError("comparison must have one preparation input")
    expected_outputs = set(PREDICTION_NAMES + PER_USER_NAMES)
    if set(manifest.get("outputs", {})) != expected_outputs:
        raise ValueError("comparison manifest does not declare all prediction tables")
    if not manifest.get("metrics", {}).get("uri"):
        raise ValueError("comparison manifest is missing metrics receipt")


def _as_rows(frame) -> list[dict]:
    return [row.asDict(recursive=True) for row in frame.collect()]


def _finite(value: object) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def validate_prediction_rows(
    rows: Iterable[dict], model_name: str, k_effective: int
) -> dict:
    """Validate one indexed prediction table and return scope diagnostics."""
    materialized = list(rows)
    user_ids = [int(row["user_idx"]) for row in materialized]
    if len(user_ids) != len(set(user_ids)):
        raise ValueError(f"{model_name}: duplicate prediction users")

    recommended_items: set[int] = set()
    for row in materialized:
        recommendations = row["recommendations"]
        if len(recommendations) != k_effective:
            raise ValueError(f"{model_name}: recommendation length differs from K")
        item_ids = [int(item["item_idx"]) for item in recommendations]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError(f"{model_name}: recommendation items are not distinct")
        if any(not _finite(item["score"]) for item in recommendations):
            raise ValueError(f"{model_name}: recommendation score is not finite")
        recommended_items.update(item_ids)

    return {
        "users": len(user_ids),
        "unique_users": len(set(user_ids)),
        "unique_recommended_items": len(recommended_items),
        "user_ids": sorted(user_ids),
    }


def compare_metric_scopes(metrics: dict[str, dict]) -> None:
    """Reject comparisons where the two models do not share the frozen scope."""
    missing = [name for name in ("als", "popularity") if name not in metrics]
    if missing:
        raise ValueError(f"missing model metrics: {', '.join(missing)}")
    for field in COMPARABLE_SCOPE_FIELDS:
        if metrics["als"].get(field) != metrics["popularity"].get(field):
            raise ValueError(f"model scope differs for {field}")
    for model_name in ("als", "popularity"):
        for field in (
            "generated_users",
            "evaluation_users",
            "missing_prediction_users",
        ):
            value = metrics[model_name].get(field)
            if not isinstance(value, int) or value < 0:
                raise ValueError(
                    f"{model_name}: {field} must be a non-negative integer"
                )
        for field in METRIC_FIELDS:
            if not _finite(metrics[model_name].get(field)):
                raise ValueError(f"{model_name}: metric {field} is not finite")
            if not 0 <= float(metrics[model_name][field]) <= 1:
                raise ValueError(f"{model_name}: metric {field} is outside [0, 1]")


def coverage_for_users(rows: Iterable[dict], user_ids: set[int]) -> int:
    """Count distinct recommended items for the frozen evaluation users."""
    items = {
        int(recommendation["item_idx"])
        for row in rows
        if int(row["user_idx"]) in user_ids
        for recommendation in row["recommendations"]
    }
    return len(items)


def _metric_delta(metrics: dict[str, dict]) -> dict[str, float]:
    return {
        field: round(
            float(metrics["als"][field]) - float(metrics["popularity"][field]), 12
        )
        for field in METRIC_FIELDS
    }


def _write_summary(
    path: Path, metrics: dict[str, dict], delta: dict[str, float]
) -> None:
    fieldnames = ["model", *METRIC_FIELDS, *SCOPE_FIELDS]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for model in ("als", "popularity"):
            writer.writerow(
                {
                    "model": model,
                    **{field: metrics[model][field] for field in METRIC_FIELDS},
                    **{field: metrics[model][field] for field in SCOPE_FIELDS},
                }
            )
        writer.writerow({"model": "als_minus_popularity", **delta})


def _write_report(path: Path, review: dict) -> None:
    als = review["metrics"]["als"]
    popularity = review["metrics"]["popularity"]
    delta = review["metric_delta_als_minus_popularity"]
    counts = review["counts"]
    generation_scope = review["generation_scope"]
    lines = [
        "# M3 comparison review",
        "",
        "Status: **provisional development review**; not an official frozen "
        "comparison.",
        "",
        "## Scope",
        "",
        f"- Run: `{review['run_id']}`, attempt `{review['attempt_id']}`",
        f"- Protocol: `{review['protocol_version']}`, "
        f"K={als['k_requested']} (effective {als['k_effective']})",
        f"- Generation scope: `{generation_scope}`",
        f"- Train interactions/users/items: {counts['train_interactions']} / "
        f"{counts['train_users']} / {counts['candidate_items']}",
        f"- Evaluation users/eligible pairs: {counts['evaluation_users']} / "
        f"{counts['eligible_pairs']}",
        f"- ALS generated users / missing predictions: {als['generated_users']} / "
        f"{als['missing_prediction_users']}",
        f"- Popularity generated users / missing predictions: "
        f"{popularity['generated_users']} / {popularity['missing_prediction_users']}",
        "",
        "## Metrics",
        "",
        "| Model | MAP@10 | Recall@10 | Coverage@10 |",
        "|---|---:|---:|---:|",
        f"| ALS | {als['map_at_k']:.6f} | "
        f"{als['recall_at_k']:.6f} | {als['catalog_coverage_at_k']:.6f} |",
        f"| Popularity | {popularity['map_at_k']:.6f} | "
        f"{popularity['recall_at_k']:.6f} | "
        f"{popularity['catalog_coverage_at_k']:.6f} |",
        f"| ALS − Popularity | {delta['map_at_k']:.6f} | "
        f"{delta['recall_at_k']:.6f} | "
        f"{delta['catalog_coverage_at_k']:.6f} |",
        "",
        "## Data review",
        "",
        f"- Events/users/dates: {review['data_profile']['events']} / "
        f"{review['data_profile']['users']} / "
        f"{review['data_profile']['active_dates']}.",
        f"- Unknown category share: "
        f"{review['data_profile']['unknown_category_share']:.4%}.",
        f"- Cold users/items before eligibility: {counts['cold_users']} / "
        f"{counts['cold_items']}.",
        f"- Excluded raw label users: {counts['excluded_label_users']}.",
        "",
        "## Limitations",
        "",
        f"- The cohort contains {counts['evaluation_users']} evaluation users and "
        f"{counts['eligible_pairs']} eligible purchase pairs; interpret quality "
        "metrics in light of this population.",
        (
            "- Generation used evaluation users only; the full serving pipeline "
            "must not consume this eval-only output."
            if generation_scope == "evaluation_users"
            else "- Generation used all training users; eval-only generation is "
            "available for direct model comparison."
        ),
        "- This is a development chronological holdout, not a final-test or "
        "production result.",
        "- Runtime is one local Spark observation and does not establish scalability.",
        "- M2/M3 consumer acceptance and H04 independent reproduction remain pending.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def run_review(
    comparison_manifest_path: str,
    preparation_manifest_path: str,
    profile_path: str,
    output_path: str,
    *,
    run_id: str,
    attempt_id: str,
    source_run_id: str | None = None,
    source_attempt_id: str | None = None,
    sample_users: int = 5,
) -> dict:
    """Run the bounded M3 consumer review and publish a new evidence packet."""
    output = Path(output_path)
    if output.exists():
        raise FileExistsError("review output already exists; use a new attempt path")

    workspace_root = _receiver_root(comparison_manifest_path)
    comparison = read_json(comparison_manifest_path)
    validate_comparison_manifest(comparison)
    generation_scope = comparison.get("generation_scope", "all_train_users")
    source_run_id = source_run_id or run_id
    source_attempt_id = source_attempt_id or attempt_id
    if (
        comparison["run_id"] != source_run_id
        or comparison["attempt_id"] != source_attempt_id
    ):
        raise ValueError("comparison identity differs from requested review identity")
    if comparison["final_test_data_read"] is not False:
        raise ValueError("review input must not read final-test data")

    preparation = read_json(preparation_manifest_path)
    profile = read_json(profile_path)
    metrics = read_json(_workspace_path(comparison["metrics"]["uri"], workspace_root))
    compare_metric_scopes(metrics)
    k_effective = int(metrics["als"]["k_effective"])

    spark = create_local_spark("m3-comparison-review")
    spark.sparkContext.setLogLevel("WARN")
    try:
        predictions = {
            name: _as_rows(
                spark.read.parquet(
                    str(
                        _workspace_path(
                            comparison["outputs"][name]["uri"], workspace_root
                        )
                    )
                )
            )
            for name in PREDICTION_NAMES
        }
        per_user = {
            name: _as_rows(
                spark.read.parquet(
                    str(
                        _workspace_path(
                            comparison["outputs"][name]["uri"], workspace_root
                        )
                    )
                )
            )
            for name in PER_USER_NAMES
        }
        evaluation_users = {
            int(row["user_idx"])
            for row in _as_rows(
                spark.read.parquet(
                    str(
                        _workspace_path(
                            preparation["outputs"]["evaluation_users"]["uri"],
                            workspace_root,
                        )
                    )
                )
            )
        }
        labels = {
            int(row["user_idx"]): [int(item) for item in row["relevant"]]
            for row in _as_rows(
                spark.read.parquet(
                    str(
                        _workspace_path(
                            preparation["outputs"]["development_labels"]["uri"],
                            workspace_root,
                        )
                    )
                )
            )
        }
        user_mapping = {
            int(row["user_idx"]): int(row["user_id"])
            for row in _as_rows(
                spark.read.parquet(
                    str(
                        _workspace_path(
                            preparation["outputs"]["user_mapping"]["uri"],
                            workspace_root,
                        )
                    )
                )
            )
        }
        item_mapping = {
            int(row["item_idx"]): int(row["product_id"])
            for row in _as_rows(
                spark.read.parquet(
                    str(
                        _workspace_path(
                            preparation["outputs"]["item_mapping"]["uri"],
                            workspace_root,
                        )
                    )
                )
            )
        }
    finally:
        spark.stop()

    prediction_diagnostics = {
        model: validate_prediction_rows(
            predictions[f"{model}_predictions"], model, k_effective
        )
        for model in ("als", "popularity")
    }
    per_user_sets = {
        name: {int(row["user_idx"]) for row in rows} for name, rows in per_user.items()
    }
    if per_user_sets["als_per_user_metrics"] != evaluation_users:
        raise ValueError("ALS per-user metrics do not match frozen evaluation users")
    if per_user_sets["popularity_per_user_metrics"] != evaluation_users:
        raise ValueError(
            "popularity per-user metrics do not match frozen evaluation users"
        )
    for model in ("als", "popularity"):
        generated_user_ids = set(prediction_diagnostics[model]["user_ids"])
        if generation_scope == "evaluation_users":
            if not generated_user_ids.issubset(evaluation_users):
                raise ValueError(
                    f"{model} eval-only predictions include non-evaluation users"
                )
            expected_missing = len(evaluation_users - generated_user_ids)
            if metrics[model]["generated_users"] != len(generated_user_ids):
                raise ValueError(
                    f"{model}: generated-user count differs from read-back"
                )
            if metrics[model]["missing_prediction_users"] != expected_missing:
                raise ValueError(f"{model}: missing-user count differs from read-back")

    coverage = {
        model: coverage_for_users(predictions[f"{model}_predictions"], evaluation_users)
        / float(metrics[model]["candidate_items"])
        for model in ("als", "popularity")
    }
    for model in ("als", "popularity"):
        if not math.isclose(
            coverage[model],
            float(metrics[model]["catalog_coverage_at_k"]),
            rel_tol=1e-9,
            abs_tol=1e-12,
        ):
            raise ValueError(f"{model}: coverage read-back differs from metrics")

    examples = []
    for user_idx in sorted(evaluation_users)[: max(0, sample_users)]:
        example = {
            "user_idx": user_idx,
            "user_id": user_mapping[user_idx],
            "relevant_product_ids": sorted(
                item_mapping[item] for item in labels[user_idx]
            ),
            "recommendations": {},
        }
        for model in ("als", "popularity"):
            row = next(
                item
                for item in predictions[f"{model}_predictions"]
                if int(item["user_idx"]) == user_idx
            )
            example["recommendations"][model] = [
                {
                    "product_id": item_mapping[int(item["item_idx"])],
                    "rank": rank,
                    "score": float(item["score"]),
                }
                for rank, item in enumerate(row["recommendations"], start=1)
            ]
        examples.append(example)

    prep_counts = preparation["counts"]
    data_profile = {
        "events": int(profile["totals"]["events"]),
        "users": int(profile["totals"]["users"]),
        "products": int(profile["totals"]["products"]),
        "active_dates": len(profile["daily"]),
        "category_ids": int(profile["totals"]["category_ids"]),
        "category_codes_including_unknown": int(
            profile["totals"]["category_codes_including_unknown"]
        ),
        "unknown_category_share": next(
            int(row["events"]) / int(profile["totals"]["events"])
            for row in profile["category_codes"]
            if row["category_code"] == "unknown"
        ),
        "zero_price_events": int(profile["totals"]["zero_price_events"]),
    }
    counts = {
        "train_interactions": int(prep_counts["train_interactions"]),
        "train_users": int(prep_counts["train_users"]),
        "candidate_items": int(prep_counts["train_items"]),
        "evaluation_users": int(prep_counts["evaluation_users"]),
        "eligible_pairs": int(prep_counts["eligible_pairs"]),
        "cold_users": int(prep_counts["cold_users"]),
        "cold_items": int(prep_counts["cold_items"]),
        "excluded_label_users": int(prep_counts["excluded_label_users"]),
    }
    review = {
        "status": "completed_provisional_review",
        "consumer_acceptance": "pending",
        "official_comparison": False,
        "stage": "m3_comparison_review",
        "run_id": run_id,
        "attempt_id": attempt_id,
        "protocol_version": comparison["protocol_version"],
        "generation_scope": generation_scope,
        "comparison_manifest": file_reference(comparison_manifest_path),
        "comparison_run_id": source_run_id,
        "comparison_attempt_id": source_attempt_id,
        "preparation_manifest": file_reference(preparation_manifest_path),
        "eda_profile": file_reference(profile_path),
        "comparison_code": comparison["code_sha"],
        "counts": counts,
        "data_profile": data_profile,
        "metrics": metrics,
        "metric_delta_als_minus_popularity": _metric_delta(metrics),
        "prediction_readback": prediction_diagnostics,
        "evaluation_population_equal": True,
        "coverage_readback": coverage,
        "raw_id_examples": examples,
        "final_test_data_read": False,
        "limitations": [
            f"The cohort contains {counts['evaluation_users']} evaluation users and "
            f"{counts['eligible_pairs']} eligible purchase pairs; quality claims "
            "remain population-limited.",
            (
                "Eval-only generation is for direct comparison only; serving and "
                "full-pipeline activation remain blocked."
                if generation_scope == "evaluation_users"
                else "The comparison used all-train generation; eval-only mode is "
                "available for a direct comparison rerun."
            ),
            "Development chronological holdout only; no final-test or production "
            "claim.",
            "One local Spark runtime observation; no scalability claim.",
            "H04 independent reproduction and owner acceptance remain pending.",
        ],
    }

    output.mkdir(parents=True)
    summary_path = output / "comparison_summary.csv"
    examples_path = output / "top_k_examples.json"
    review_path = output / "review.json"
    report_path = output / "review.md"
    _write_summary(summary_path, metrics, review["metric_delta_als_minus_popularity"])
    write_json(examples_path.as_posix(), {"status": "passed", "examples": examples})
    _write_report(report_path, review)
    review["review_code"] = file_reference(Path(__file__).as_posix())
    review["output_checksums"] = [
        file_reference(path.as_posix())
        for path in (summary_path, examples_path, report_path)
    ]
    write_json(review_path.as_posix(), review)
    receipt = {
        "status": review["status"],
        "stage": review["stage"],
        "run_id": run_id,
        "attempt_id": attempt_id,
        "comparison_manifest": review["comparison_manifest"],
        "preparation_manifest": review["preparation_manifest"],
        "outputs": [
            file_reference(path.as_posix())
            for path in (review_path, summary_path, examples_path, report_path)
        ],
        "counts": counts,
        "metrics": metrics,
        "metric_delta_als_minus_popularity": review[
            "metric_delta_als_minus_popularity"
        ],
        "official_comparison": False,
        "consumer_acceptance": "pending",
        "final_test_data_read": False,
    }
    write_json((output / "manifest.json").as_posix(), receipt)
    print(f"PASS: M3 provisional comparison review; output={output.as_posix()}")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comparison-manifest", required=True)
    parser.add_argument("--preparation-manifest", required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--source-run-id")
    parser.add_argument("--source-attempt-id")
    parser.add_argument("--sample-users", type=int, default=5)
    args = parser.parse_args(argv)
    try:
        run_review(
            args.comparison_manifest,
            args.preparation_manifest,
            args.profile,
            args.output,
            run_id=args.run_id,
            attempt_id=args.attempt_id,
            source_run_id=args.source_run_id,
            source_attempt_id=args.source_attempt_id,
            sample_users=args.sample_users,
        )
        return 0
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(f"M3 comparison review failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
