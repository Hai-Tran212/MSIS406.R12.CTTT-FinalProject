"""Compare bounded implicit ALS and popularity on one frozen development experiment.

Intuition: model comparison is meaningful only when inputs, candidates, labels
and evaluation users stay identical. Save/reload ALS before generating its final
predictions so the published comparison describes the persisted model.

Schema: input is a completed ml_preparation attempt. Output contains model/,
four Parquet tables (predictions and per-user metrics for each model), a shared
metrics.json comparison and a completed manifest with input/config/model bytes.
Pipeline: enforce development bounds -> verify preparation -> fit/save/reload ALS ->
predict both models -> shared evaluator -> read-back -> publish manifest last.
"""

import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import math
import re
import sys
import time

from pyspark.ml.recommendation import ALSModel

from common.spark import create_stage_spark
from common.storage import (
    attempt_path,
    file_reference,
    output_references,
    read_json,
    write_json,
)
from models.als import (
    fit_als,
    generation_scope,
    generation_user_count,
    load_als_config,
    recommend_als,
    validate_model_readback,
)
from models.development_io import preparation_input, validate_outputs
from models.popularity import fit_popularity, load_popularity_config
from models.preparation import OUTPUT_SCHEMAS
from models.artifacts import artifact_path, check_execution
from models.protocol import load_protocol
from models.scoring import recommend_als_blockwise
from models.ranking import PREDICTION_SCHEMA, USER_METRIC_SCHEMA, evaluate_ranking


TABLE_SCHEMAS = {
    "als_predictions": PREDICTION_SCHEMA,
    "als_per_user_metrics": USER_METRIC_SCHEMA,
    "popularity_predictions": PREDICTION_SCHEMA,
    "popularity_per_user_metrics": USER_METRIC_SCHEMA,
}


def model_references(root):
    """Include Spark model JSON metadata as well as factors; ignore hidden CRC files."""
    return [
        file_reference(path.as_posix())
        for path in sorted(root.rglob("*"))
        if path.is_file()
        and not any(part.startswith(".") for part in path.relative_to(root).parts)
    ]


def table_references(root):
    return [
        reference
        for name in sorted(TABLE_SCHEMAS)
        for reference in output_references((root / name).as_posix())
    ]


def validate_als_manifest(manifest):
    """Check receipt identities/counts/bytes, without fitting or evaluating a model."""
    if (manifest.get("status"), manifest.get("stage"), manifest.get("mode")) != (
        "completed",
        "als_development",
        "development",
    ) or manifest.get("final_test_data_read") is not False:
        raise ValueError("expected a completed development ALS manifest")
    for key in ("run_id", "attempt_id"):
        if not isinstance(manifest.get(key), str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.-]*", manifest[key]
        ):
            raise ValueError(f"invalid {key}")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", manifest.get("code_sha", "")):
        raise ValueError("code_sha must be a full Git SHA")
    duration = manifest["duration_seconds"]
    if (
        type(duration) not in (int, float)
        or not math.isfinite(duration)
        or duration < 0
    ):
        raise ValueError("duration must be finite and nonnegative")
    config = load_als_config(artifact_path(manifest["config"]["uri"]))
    protocol_ref = file_reference(
        artifact_path(config["evaluation_protocol"]).as_posix()
    )
    popularity_ref = file_reference(
        artifact_path(config["popularity_config"]).as_posix()
    )
    protocol = load_protocol(protocol_ref["uri"])
    popularity = load_popularity_config(popularity_ref["uri"])
    if (
        manifest["protocol"] != protocol_ref
        or manifest["popularity_config"] != popularity_ref
        or artifact_path(popularity["evaluation_protocol"])
        != artifact_path(protocol_ref["uri"])
        or manifest["parameters"] != config["parameters"]
        or manifest["baseline_version"] != config["baseline_version"]
        or manifest["baseline_status"] != config["status"]
        or manifest["protocol_version"] != protocol["protocol_version"]
        or manifest["protocol_status"] != protocol["status"]
    ):
        raise ValueError("ALS/comparison config differs from the recorded experiment")
    if len(manifest["input_manifests"]) != 1:
        raise ValueError("one preparation manifest is required")
    upstream = manifest["input_manifests"][0]
    source = preparation_input(upstream["uri"], manifest["input_uri"], protocol_ref)
    counts = manifest["counts"]
    requested = generation_user_count(config, source["counts"])
    if manifest.get("generation_scope", "all_train_users") != generation_scope(config):
        raise ValueError("ALS generation scope differs from the recorded config")
    if any(type(value) is not int or value < 0 for value in counts.values()):
        raise ValueError("ALS counts must be nonnegative integers")
    if (
        manifest["contract_version"] != source["contract_version"]
        or counts["train_interactions"] != source["counts"]["train_interactions"]
        or counts["train_users"] != source["counts"]["train_users"]
        or counts["candidate_items"] != source["counts"]["train_items"]
        or counts["evaluation_users"] != source["counts"]["evaluation_users"]
        or counts["requested_users"] != requested
        or counts["cold_generation_users"] != 0
        or counts["scored_pairs"] != requested * counts["candidate_items"]
        or counts["scored_pairs"] > config["limits"]["max_scoring_pairs"]
        or counts["train_interactions"] > config["limits"]["max_train_interactions"]
    ):
        raise ValueError("ALS counts differ from the bounded preparation experiment")
    if "scoring" in config:
        scoring = manifest.get("scoring", {})
        block_users = config["scoring"]["user_block_size"]
        block_items = config["scoring"]["item_block_size"]
        expected_blocks = (
            (counts["requested_users"] + block_users - 1) // block_users
        ) * ((counts["candidate_items"] + block_items - 1) // block_items)
        if (
            any(scoring.get(key) != value for key, value in config["scoring"].items())
            or type(scoring.get("blocks_scored")) is not int
            or scoring["blocks_scored"] != expected_blocks
            or type(scoring.get("max_block_pairs")) is not int
            or scoring["max_block_pairs"]
            != min(block_users, counts["requested_users"])
            * min(block_items, counts["candidate_items"])
            or scoring.get("checkpoint_storage") != "executor_local_disk"
            or type(scoring.get("retained_topk_rows")) is not int
            or scoring["retained_topk_rows"]
            != counts["requested_users"] * min(protocol["k"], counts["candidate_items"])
        ):
            raise ValueError("ALS scoring blocks differ from the declared workload")
    root = artifact_path(manifest["output_uri"])
    if artifact_path(manifest["metrics"]["uri"]) != root / "metrics.json":
        raise ValueError("metrics must belong to the ALS attempt")
    reports = read_json(manifest["metrics"]["uri"])
    if set(reports) != {"als", "popularity"}:
        raise ValueError("both models must be evaluated")
    for report in reports.values():
        if (
            report["k_requested"] != protocol["k"]
            or report["k_effective"] != min(protocol["k"], counts["candidate_items"])
            or report["candidate_items"] != counts["candidate_items"]
            or report["evaluation_users"] != counts["evaluation_users"]
            or report["generated_users"] != requested
            or report["missing_prediction_users"] != 0
        ):
            raise ValueError("comparison population/catalog/K counts do not reconcile")
        for key in ("map_at_k", "recall_at_k", "catalog_coverage_at_k"):
            value = report[key]
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise ValueError("comparison metrics must be finite and in [0, 1]")
    if set(manifest["outputs"]) != set(TABLE_SCHEMAS):
        raise ValueError("all four comparison tables are required")
    for name, output in manifest["outputs"].items():
        expected_rows = (
            counts["evaluation_users"]
            if name.endswith("per_user_metrics")
            else requested
        )
        if (
            artifact_path(output["uri"]) != root / name
            or output["schema"] != TABLE_SCHEMAS[name]
            or output["rows"] != expected_rows
        ):
            raise ValueError(f"invalid ALS output declaration: {name}")
    if table_references(root) != manifest["output_checksums"]:
        raise ValueError("ALS table inventory/checksums differ")
    model_root = artifact_path(manifest["model"]["uri"])
    if (
        model_root != root / "model"
        or not manifest["model"]["files"]
        or model_references(model_root) != manifest["model"]["files"]
    ):
        raise ValueError("ALS model inventory/checksums differ")
    for reference in (upstream, manifest["config"], manifest["metrics"]):
        if file_reference(artifact_path(reference["uri"]).as_posix()) != reference:
            raise ValueError("ALS input/config/metrics checksum mismatch")


def run_stage(spark, args):
    started = time.monotonic()
    check_execution(args, spark.sparkContext.master)
    config_ref = file_reference(artifact_path(args.config).as_posix())
    config = load_als_config(args.config)
    protocol_ref = file_reference(
        artifact_path(config["evaluation_protocol"]).as_posix()
    )
    protocol = load_protocol(protocol_ref["uri"])
    popularity_ref = file_reference(
        artifact_path(config["popularity_config"]).as_posix()
    )
    popularity = load_popularity_config(popularity_ref["uri"])
    if artifact_path(popularity["evaluation_protocol"]) != artifact_path(
        protocol_ref["uri"]
    ):
        raise ValueError("ALS and popularity must use the identical protocol")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.code_sha):
        raise ValueError("code_sha must be a full Git SHA")
    root = artifact_path(
        attempt_path(args.output, args.run_id, "als_development", args.attempt_id)
    )
    input_root = artifact_path(args.input)
    if root.is_relative_to(input_root) or input_root.is_relative_to(root):
        raise ValueError("input and output attempt must not overlap")
    if root.exists():
        raise FileExistsError("attempt already exists; use a new attempt_id")
    # Fail from metadata before hashing/reading an oversized preparation artifact.
    header = read_json(artifact_path(args.input_manifest).as_posix())
    if (
        header["counts"]["train_interactions"]
        > config["limits"]["max_train_interactions"]
        or generation_user_count(config, header["counts"])
        * header["counts"]["train_items"]
        > config["limits"]["max_scoring_pairs"]
    ):
        raise ValueError("preparation exceeds ALS local limits")
    upstream = file_reference(artifact_path(args.input_manifest).as_posix())
    source = preparation_input(args.input_manifest, input_root, protocol_ref)
    cached = []
    resources = ExitStack()

    def cache(frame):
        cached.append(frame.persist())
        return cached[-1]

    try:
        inputs = {
            name: cache(spark.read.parquet(source["outputs"][name]["uri"]))
            for name in OUTPUT_SCHEMAS
        }
        train, catalog = inputs["train_interactions"], inputs["item_mapping"]
        train_users = inputs["user_mapping"].select("user_idx")
        users = (
            inputs["evaluation_users"]
            if generation_scope(config) == "evaluation_users"
            else train_users
        )
        if users.count() != generation_user_count(config, source["counts"]):
            raise ValueError("generation population count differs from preparation")
        if (
            generation_scope(config) == "evaluation_users"
            and users.join(train_users, "user_idx", "left_anti").limit(1).count()
        ):
            raise ValueError(
                "evaluation generation users must belong to train mappings"
            )
        model = fit_als(train, catalog, config)
        root.mkdir(parents=True, exist_ok=False)
        model_root = root / "model"
        model.write().save(model_root.as_posix())  # No overwrite, even on retries.
        restored = ALSModel.load(model_root.as_posix())
        validate_model_readback(model, restored, train_users, catalog)
        scoring = None
        if "scoring" in config:
            als_predictions, diagnostics, scoring = resources.enter_context(
                recommend_als_blockwise(
                    restored,
                    users,
                    catalog,
                    protocol["k"],
                    config["limits"]["max_scoring_pairs"],
                    user_block_size=config["scoring"]["user_block_size"],
                    item_block_size=config["scoring"]["item_block_size"],
                )
            )
        else:
            # Historical configs/receipts retain the bounded Cartesian path.
            als_predictions, diagnostics = recommend_als(
                restored,
                users,
                catalog,
                protocol["k"],
                config["limits"]["max_scoring_pairs"],
            )
        _, popularity_predictions = fit_popularity(train, catalog, users, protocol["k"])
        frames, reports = {}, {}
        for name, predictions in (
            ("als", als_predictions),
            ("popularity", popularity_predictions),
        ):
            predictions = cache(predictions)
            per_user, report = evaluate_ranking(
                predictions,
                inputs["development_labels"],
                inputs["evaluation_users"],
                catalog,
                protocol["k"],
            )
            frames[f"{name}_predictions"] = predictions
            frames[f"{name}_per_user_metrics"] = cache(per_user)
            reports[name] = report
        for name, frame in frames.items():
            frame.write.mode("errorifexists").parquet((root / name).as_posix())
        outputs = validate_outputs(spark, root, frames)
        metrics_path = (root / "metrics.json").as_posix()
        write_json(metrics_path, reports)
        if read_json(metrics_path) != reports:
            raise ValueError("comparison metrics JSON read-back differs")
        counts = {
            **diagnostics,
            **{
                name: source["counts"][name]
                for name in ("train_interactions", "train_users", "evaluation_users")
            },
            "candidate_items": source["counts"]["train_items"],
        }
        manifest = {
            "status": "completed",
            "stage": "als_development",
            "mode": "development",
            "generation_scope": generation_scope(config),
            "run_id": args.run_id,
            "attempt_id": args.attempt_id,
            "code_sha": args.code_sha,
            "baseline_version": config["baseline_version"],
            "baseline_status": config["status"],
            "protocol_version": protocol["protocol_version"],
            "protocol_status": protocol["status"],
            "contract_version": source["contract_version"],
            "parameters": config["parameters"],
            "input_uri": input_root.as_posix(),
            "input_manifests": [upstream],
            "config": config_ref,
            "protocol": protocol_ref,
            "popularity_config": popularity_ref,
            "final_test_data_read": False,
            "output_uri": root.as_posix(),
            "outputs": outputs,
            "model": {
                "uri": model_root.as_posix(),
                "files": model_references(model_root),
            },
            "metrics": file_reference(metrics_path),
            "counts": counts,
            "output_checksums": table_references(root),
            "runtime": {
                "spark": spark.version,
                "timezone": spark.conf.get("spark.sql.session.timeZone"),
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": time.monotonic() - started,
        }
        if scoring is not None:
            manifest["scoring"] = scoring
        validate_als_manifest(manifest)
        write_json((root / "manifest.json").as_posix(), manifest)
        return manifest
    finally:
        for frame in reversed(cached):
            frame.unpersist()
        resources.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "input",
        "input-manifest",
        "output",
        "config",
        "run-id",
        "attempt-id",
        "code-sha",
    ):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--storage", choices=("local", "gcs"), default="local")
    args = parser.parse_args(argv)
    spark = None
    try:
        check_execution(args)
        spark = create_stage_spark("implicit-als-development")
        spark.sparkContext.setLogLevel("WARN")
        manifest = run_stage(spark, args)
        print(f"PASS: development ALS comparison; output={manifest['output_uri']}")
        return 0
    except Exception as exc:
        print(f"ALS failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
