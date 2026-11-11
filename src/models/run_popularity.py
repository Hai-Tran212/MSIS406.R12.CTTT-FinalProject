"""Run the bounded development baseline from a completed preparation attempt.

Intuition: reuse the frozen train catalog, labels and users rather than deriving
a new experiment while fitting a model. Publish a receipt only after predictions
and metrics have survived disk round-trips.

Schema: input is an ml_preparation manifest and its five Parquet tables. Output
is item_scores, predictions, per_user_metrics, metrics.json and manifest.json.
Pipeline: verify input/config bytes -> fit train-only popularity -> evaluate ->
write a new attempt -> read back -> recheck provenance -> publish the receipt.
This route defaults to local I/O; GCS is explicit. It has no final-test mode.
"""

import argparse
from datetime import datetime, timezone
import math
import re
import sys
import time

from common.spark import create_stage_spark
from common.storage import (
    attempt_path,
    file_reference,
    output_references,
    read_json,
    write_json,
)
from models.development_io import preparation_input, validate_outputs
from models.popularity import fit_popularity, load_popularity_config
from models.preparation import OUTPUT_SCHEMAS
from models.artifacts import artifact_path, check_execution
from models.protocol import load_protocol
from models.ranking import PREDICTION_SCHEMA, USER_METRIC_SCHEMA, evaluate_ranking


TABLE_SCHEMAS = {
    "item_scores": {"item_idx": "int", "product_id": "bigint", "score": "double"},
    "predictions": PREDICTION_SCHEMA,
    "per_user_metrics": USER_METRIC_SCHEMA,
}
TABLE_COUNTS = {
    "item_scores": "candidate_items",
    "predictions": "generated_users",
    "per_user_metrics": "evaluation_users",
}


def validate_popularity_manifest(manifest):
    """Check receipt metadata and bytes, without recomputing Spark metrics.

    The input owner validates preparation provenance, including its restricted
    development selection. This validator adds model config, output inventory,
    metric/count relationships and checksums for this particular stage.
    """
    if (
        manifest.get("status") != "completed"
        or manifest.get("stage") != "popularity_development"
        or manifest.get("mode") != "development"
        or manifest.get("final_test_data_read") is not False
    ):
        raise ValueError("expected a completed development popularity manifest")
    attempt_path(
        "unused", manifest["run_id"], manifest["stage"], manifest["attempt_id"]
    )
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", manifest.get("code_sha", "")):
        raise ValueError("code_sha must be a full Git SHA")
    duration = manifest["duration_seconds"]
    if (
        type(duration) not in (int, float)
        or not math.isfinite(duration)
        or duration < 0
    ):
        raise ValueError("duration must be finite and nonnegative")
    config = load_popularity_config(artifact_path(manifest["config"]["uri"]))
    protocol_ref = file_reference(
        artifact_path(config["evaluation_protocol"]).as_posix()
    )
    protocol = load_protocol(protocol_ref["uri"])
    if (
        manifest["protocol"] != protocol_ref
        or manifest["baseline_version"] != config["baseline_version"]
        or manifest["baseline_status"] != config["status"]
        or manifest["protocol_version"] != protocol["protocol_version"]
        or manifest["protocol_status"] != protocol["status"]
    ):
        raise ValueError("baseline/protocol metadata differs from recorded config")
    if len(manifest["input_manifests"]) != 1:
        raise ValueError("one preparation manifest is required")
    upstream = manifest["input_manifests"][0]
    source = preparation_input(upstream["uri"], manifest["input_uri"], protocol_ref)
    if manifest["contract_version"] != source["contract_version"]:
        raise ValueError("contract version differs from preparation")
    root = artifact_path(manifest["output_uri"])
    if artifact_path(manifest["metrics"]["uri"]) != root / "metrics.json":
        raise ValueError("metrics must belong to the output attempt")
    report = read_json(manifest["metrics"]["uri"])
    counts = manifest["counts"]
    if any(type(value) is not int or value < 0 for value in counts.values()):
        raise ValueError("counts must be nonnegative integers")
    if (
        counts["train_interactions"] != source["counts"]["train_interactions"]
        or counts["generated_users"] != source["counts"]["train_users"]
        or counts["candidate_items"] != source["counts"]["train_items"]
        or counts["evaluation_users"] != source["counts"]["evaluation_users"]
        or counts["missing_prediction_users"] != 0
        or report["k_requested"] != protocol["k"]
        or report["k_effective"] != min(protocol["k"], counts["candidate_items"])
        or any(report[key] != counts[key] for key in TABLE_COUNTS.values())
        or report["missing_prediction_users"] != counts["missing_prediction_users"]
    ):
        raise ValueError("baseline counts/metrics differ from the frozen experiment")
    for key in ("map_at_k", "recall_at_k", "catalog_coverage_at_k"):
        value = report[key]
        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= 1
        ):
            raise ValueError("ranking metrics must be finite and between zero and one")
    if set(manifest["outputs"]) != set(TABLE_SCHEMAS):
        raise ValueError("all three popularity tables are required")
    for name, output in manifest["outputs"].items():
        if (
            artifact_path(output["uri"]) != root / name
            or output["schema"] != TABLE_SCHEMAS[name]
            or output["rows"] != counts[TABLE_COUNTS[name]]
        ):
            raise ValueError(f"invalid output declaration: {name}")
    # Re-enumeration rejects both missing parts and newly added, unrecorded parts.
    if output_references(root.as_posix()) != manifest["output_checksums"]:
        raise ValueError("output inventory/checksums differ from the manifest")
    covered = {
        artifact_path(ref["uri"]).relative_to(root).parts[0]
        for ref in manifest["output_checksums"]
    }
    if covered != set(TABLE_SCHEMAS):
        raise ValueError("output checksums must cover every popularity table")
    for reference in (upstream, manifest["config"], manifest["metrics"]):
        if file_reference(artifact_path(reference["uri"]).as_posix()) != reference:
            raise ValueError("popularity input/config/metrics checksum mismatch")


def run_stage(spark, args):
    started = time.monotonic()
    check_execution(args, spark.sparkContext.master)
    config_ref = file_reference(artifact_path(args.config).as_posix())
    config = load_popularity_config(args.config)
    protocol_ref = file_reference(
        artifact_path(config["evaluation_protocol"]).as_posix()
    )
    protocol = load_protocol(protocol_ref["uri"])
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.code_sha):
        raise ValueError("code_sha must be a full Git SHA")
    root = artifact_path(
        attempt_path(
            args.output, args.run_id, "popularity_development", args.attempt_id
        )
    )
    input_root = artifact_path(args.input)
    if root.is_relative_to(input_root) or input_root.is_relative_to(root):
        raise ValueError("input and output attempt must not overlap")
    if root.exists():
        raise FileExistsError("attempt already exists; use a new attempt_id")
    upstream = file_reference(artifact_path(args.input_manifest).as_posix())
    source = preparation_input(args.input_manifest, input_root, protocol_ref)
    cached = []

    def cache(frame):
        cached.append(frame.persist())
        return cached[-1]

    try:
        inputs = {
            name: cache(spark.read.parquet(source["outputs"][name]["uri"]))
            for name in OUTPUT_SCHEMAS
        }
        scores, predictions = fit_popularity(
            inputs["train_interactions"],
            inputs["item_mapping"],
            inputs["user_mapping"].select("user_idx"),
            protocol["k"],
        )
        scores, predictions = cache(scores), cache(predictions)
        per_user, report = evaluate_ranking(
            predictions,
            inputs["development_labels"],
            inputs["evaluation_users"],
            inputs["item_mapping"],
            protocol["k"],
        )
        frames = {
            "item_scores": scores,
            "predictions": predictions,
            "per_user_metrics": cache(per_user),
        }
        root.mkdir(parents=True, exist_ok=False)
        for name, frame in frames.items():
            frame.write.mode("errorifexists").parquet((root / name).as_posix())
        outputs = validate_outputs(spark, root, frames)
        metrics_path = (root / "metrics.json").as_posix()
        write_json(metrics_path, report)
        if read_json(metrics_path) != report:
            raise ValueError("metrics JSON read-back differs")
        counts = {
            key: report[key]
            for key in (
                "candidate_items",
                "generated_users",
                "evaluation_users",
                "missing_prediction_users",
            )
        }
        counts["train_interactions"] = source["counts"]["train_interactions"]
        manifest = {
            "status": "completed",
            "stage": "popularity_development",
            "mode": "development",
            "run_id": args.run_id,
            "attempt_id": args.attempt_id,
            "code_sha": args.code_sha,
            "baseline_version": config["baseline_version"],
            "baseline_status": config["status"],
            "protocol_version": protocol["protocol_version"],
            "protocol_status": protocol["status"],
            "contract_version": source["contract_version"],
            "input_uri": input_root.as_posix(),
            "input_manifests": [upstream],
            "config": config_ref,
            "protocol": protocol_ref,
            "final_test_data_read": False,
            "output_uri": root.as_posix(),
            "outputs": outputs,
            "metrics": file_reference(metrics_path),
            "counts": counts,
            "output_checksums": output_references(root.as_posix()),
            "runtime": {
                "spark": spark.version,
                "timezone": spark.conf.get("spark.sql.session.timeZone"),
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": time.monotonic() - started,
        }
        validate_popularity_manifest(manifest)
        write_json((root / "manifest.json").as_posix(), manifest)
        return manifest
    finally:
        for frame in reversed(cached):
            frame.unpersist()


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
        spark = create_stage_spark("weighted-popularity-development")
        spark.sparkContext.setLogLevel("WARN")
        manifest = run_stage(spark, args)
        print(f"PASS: development popularity; output={manifest['output_uri']}")
        return 0
    except Exception as exc:
        print(f"Popularity failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
