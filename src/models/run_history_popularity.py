"""Run the additive history baseline on a completed development preparation.

Reuse the owner's preparation, popularity and evaluator. Publish a create-only
receipt after table round-trips and metric recomputation; never change H03.
code_sha is the declared Git base; implementation_files pins extension bytes,
including a working-tree implementation used before its publishing commit.
"""

import argparse
from datetime import datetime, timezone
import math
from pathlib import Path
import re
import sys
import time

from common.spark import create_local_spark
from common.storage import (
    attempt_path,
    file_reference,
    output_references,
    read_json,
    write_json,
)
from models.artifacts import artifact_path, check_execution, check_manifest_access
from models.development_io import preparation_input, validate_outputs
from models.history_popularity import (
    check_workload,
    fit_history_popularity,
    load_history_config,
)
from models.popularity import load_popularity_config
from models.preparation import OUTPUT_COUNTS, OUTPUT_SCHEMAS
from models.protocol import load_protocol
from models.ranking import PREDICTION_SCHEMA, USER_METRIC_SCHEMA, evaluate_ranking


STAGE = "history_popularity_development"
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


def implementation_references():
    root = Path(__file__).resolve().parent
    return [
        file_reference((root / name).as_posix())
        for name in ("history_popularity.py", "run_history_popularity.py")
    ]


def configuration(path):
    ref = file_reference(artifact_path(path).as_posix())
    config = load_history_config(ref["uri"])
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
        raise ValueError("history and popularity must use the identical protocol")
    return ref, config, protocol_ref, protocol, popularity_ref


def validate_history_manifest(manifest):
    check_manifest_access(manifest, "local")
    if (
        manifest.get("status") != "completed"
        or manifest.get("stage") != STAGE
        or manifest.get("mode") != "development"
        or manifest.get("generation_scope") != "evaluation_users"
        or manifest.get("final_test_data_read") is not False
    ):
        raise ValueError("expected a completed development history/popularity manifest")
    attempt_path("unused", manifest["run_id"], STAGE, manifest["attempt_id"])
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", manifest.get("code_sha", "")):
        raise ValueError("code_sha must be a full Git SHA")
    duration = manifest["duration_seconds"]
    if (
        type(duration) not in (int, float)
        or not math.isfinite(duration)
        or duration < 0
    ):
        raise ValueError("duration must be finite and nonnegative")
    ref, config, protocol_ref, protocol, popularity_ref = configuration(
        manifest["config"]["uri"]
    )
    if (
        manifest["config"] != ref
        or manifest["protocol"] != protocol_ref
        or manifest["popularity_config"] != popularity_ref
        or manifest["method_version"] != config["method_version"]
        or manifest["method_status"] != config["status"]
        or manifest["protocol_version"] != protocol["protocol_version"]
        or manifest["protocol_status"] != protocol["status"]
        or manifest["implementation_files"] != implementation_references()
    ):
        raise ValueError("method/protocol/config/implementation identity mismatch")
    if len(manifest["input_manifests"]) != 1:
        raise ValueError("one preparation manifest is required")
    upstream = manifest["input_manifests"][0]
    source = preparation_input(upstream["uri"], manifest["input_uri"], protocol_ref)
    if (
        file_reference(upstream["uri"]) != upstream
        or manifest["contract_version"] != source["contract_version"]
    ):
        raise ValueError("preparation identity mismatch")
    counts = manifest["counts"]
    expected = {
        "train_users": source["counts"]["train_users"],
        "train_interactions": source["counts"]["train_interactions"],
        "candidate_items": source["counts"]["train_items"],
        "evaluation_users": source["counts"]["evaluation_users"],
        "generated_users": source["counts"]["evaluation_users"],
        "missing_prediction_users": 0,
    }
    m = check_workload(
        expected["train_interactions"],
        expected["evaluation_users"],
        expected["candidate_items"],
        protocol["k"],
        config["limits"],
    )
    expected["candidate_pairs"] = (
        expected["evaluation_users"] * expected["candidate_items"]
    )
    expected["fallback_pairs"] = expected["evaluation_users"] * m
    if counts != expected or any(type(value) is not int for value in counts.values()):
        raise ValueError("history/popularity counts differ from the frozen experiment")
    root = artifact_path(manifest["output_uri"])
    if artifact_path(manifest["metrics"]["uri"]) != root / "metrics.json":
        raise ValueError("metrics must belong to the output attempt")
    if file_reference(manifest["metrics"]["uri"]) != manifest["metrics"]:
        raise ValueError("metrics checksum mismatch")
    report = read_json(manifest["metrics"]["uri"])
    if (
        report["k_requested"] != protocol["k"]
        or report["k_effective"] != m
        or any(report[key] != counts[key] for key in TABLE_COUNTS.values())
        or report["missing_prediction_users"] != 0
    ):
        raise ValueError("metrics differ from frozen counts/K")
    for key in ("map_at_k", "recall_at_k", "catalog_coverage_at_k"):
        value = report[key]
        if (
            type(value) not in (int, float)
            or not math.isfinite(value)
            or not 0 <= value <= 1
        ):
            raise ValueError("ranking metrics must be finite and in [0, 1]")
    if set(manifest["outputs"]) != set(TABLE_SCHEMAS):
        raise ValueError("all three history/popularity tables are required")
    for name, output in manifest["outputs"].items():
        if (
            artifact_path(output["uri"]) != root / name
            or output["schema"] != TABLE_SCHEMAS[name]
            or output["rows"] != counts[TABLE_COUNTS[name]]
        ):
            raise ValueError(f"invalid output declaration: {name}")
    references = output_references(root.as_posix())
    if references != manifest["output_checksums"] or {
        artifact_path(ref["uri"]).relative_to(root).parts[0] for ref in references
    } != set(TABLE_SCHEMAS):
        raise ValueError("output inventory/checksums differ from the manifest")


def read_back(spark, manifest):
    """Validate persisted tables and recompute metrics with the existing evaluator."""
    validate_history_manifest(manifest)
    source = read_json(manifest["input_manifests"][0]["uri"])
    frames = {}
    for name, schema in TABLE_SCHEMAS.items():
        frame = spark.read.parquet(manifest["outputs"][name]["uri"])
        if (
            dict(frame.dtypes) != schema
            or frame.count() != manifest["outputs"][name]["rows"]
        ):
            raise ValueError(f"persisted schema/count mismatch: {name}")
        frames[name] = frame
    per_user, report = evaluate_ranking(
        frames["predictions"],
        spark.read.parquet(source["outputs"]["development_labels"]["uri"]),
        spark.read.parquet(source["outputs"]["evaluation_users"]["uri"]),
        spark.read.parquet(source["outputs"]["item_mapping"]["uri"]),
        load_protocol(manifest["protocol"]["uri"])["k"],
    )
    expected = read_json(manifest["metrics"]["uri"])
    if (
        per_user.filter(per_user.recommendation_count != report["k_effective"])
        .limit(1)
        .count()
    ):
        raise ValueError(
            "history/popularity must produce a complete top-K for every user"
        )
    for key, value in expected.items():
        if isinstance(value, float):
            if not math.isclose(report[key], value, rel_tol=0, abs_tol=1e-12):
                raise ValueError(f"recomputed metric differs: {key}")
        elif report[key] != value:
            raise ValueError(f"recomputed diagnostic differs: {key}")
    actual = frames["per_user_metrics"]
    if (
        actual.exceptAll(per_user.select(actual.columns)).limit(1).count()
        or per_user.exceptAll(actual.select(per_user.columns)).limit(1).count()
    ):
        raise ValueError("persisted per-user metrics differ from recomputation")
    validate_history_manifest(manifest)
    return report


def run_stage(spark, args):
    started = time.monotonic()
    check_execution(args, spark.sparkContext.master)
    if getattr(args, "storage", "local") != "local":
        raise ValueError("history/popularity is a local development extension")
    config_ref, config, protocol_ref, protocol, popularity_ref = configuration(
        args.config
    )
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.code_sha):
        raise ValueError("code_sha must be a full Git SHA")
    root = artifact_path(attempt_path(args.output, args.run_id, STAGE, args.attempt_id))
    input_root = artifact_path(args.input)
    if root.is_relative_to(input_root) or input_root.is_relative_to(root):
        raise ValueError("input and output attempt must not overlap")
    if root.exists():
        raise FileExistsError("attempt already exists; use a new attempt_id")
    header = read_json(artifact_path(args.input_manifest).as_posix())
    m = check_workload(
        header["counts"]["train_interactions"],
        header["counts"]["evaluation_users"],
        header["counts"]["train_items"],
        protocol["k"],
        config["limits"],
    )
    upstream = file_reference(artifact_path(args.input_manifest).as_posix())
    source = preparation_input(args.input_manifest, input_root, protocol_ref)
    implementation = implementation_references()
    cached = []

    def cache(frame):
        cached.append(frame.persist())
        return cached[-1]

    try:
        inputs = {}
        for name, schema in OUTPUT_SCHEMAS.items():
            frame = cache(spark.read.parquet(source["outputs"][name]["uri"]))
            if (
                dict(frame.dtypes) != schema
                or frame.count() != source["counts"][OUTPUT_COUNTS[name]]
            ):
                raise ValueError(f"preparation schema/count mismatch: {name}")
            inputs[name] = frame
        scores, predictions = fit_history_popularity(
            inputs["train_interactions"],
            inputs["item_mapping"],
            inputs["evaluation_users"],
            protocol["k"],
            config["limits"],
        )
        predictions = cache(predictions)
        per_user, report = evaluate_ranking(
            predictions,
            inputs["development_labels"],
            inputs["evaluation_users"],
            inputs["item_mapping"],
            protocol["k"],
        )
        counts = {
            "train_users": source["counts"]["train_users"],
            "train_interactions": source["counts"]["train_interactions"],
            **{
                key: report[key]
                for key in (
                    "candidate_items",
                    "evaluation_users",
                    "generated_users",
                    "missing_prediction_users",
                )
            },
            "candidate_pairs": report["evaluation_users"] * report["candidate_items"],
            "fallback_pairs": report["evaluation_users"] * m,
        }
        frames = {
            "item_scores": cache(scores),
            "predictions": predictions,
            "per_user_metrics": cache(per_user),
        }
        root.mkdir(parents=True, exist_ok=False)
        for name, frame in frames.items():
            frame.write.mode("errorifexists").parquet((root / name).as_posix())
        outputs = validate_outputs(spark, root, frames)
        metrics_path = (root / "metrics.json").as_posix()
        write_json(metrics_path, report)
        manifest = {
            "status": "completed",
            "stage": STAGE,
            "mode": "development",
            "generation_scope": "evaluation_users",
            "run_id": args.run_id,
            "attempt_id": args.attempt_id,
            "code_sha": args.code_sha,
            "implementation_files": implementation,
            "method_version": config["method_version"],
            "method_status": config["status"],
            "protocol_version": protocol["protocol_version"],
            "protocol_status": protocol["status"],
            "contract_version": source["contract_version"],
            "input_uri": input_root.as_posix(),
            "input_manifests": [upstream],
            "config": config_ref,
            "protocol": protocol_ref,
            "popularity_config": popularity_ref,
            "final_test_data_read": False,
            "output_uri": root.as_posix(),
            "outputs": outputs,
            "metrics": file_reference(metrics_path),
            "counts": counts,
            "output_checksums": output_references(root.as_posix()),
            "runtime": {
                "spark": spark.version,
                "master": spark.sparkContext.master,
                "timezone": spark.conf.get("spark.sql.session.timeZone"),
                "driver_memory": spark.sparkContext.getConf().get(
                    "spark.driver.memory", "Spark default"
                ),
                "shuffle_partitions": spark.conf.get("spark.sql.shuffle.partitions"),
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": 0.0,
        }
        read_back(spark, manifest)
        manifest["duration_seconds"] = time.monotonic() - started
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
    parser.add_argument("--storage", choices=("local",), default="local")
    args = parser.parse_args(argv)
    spark = None
    try:
        check_execution(args)
        spark = create_local_spark("history-popularity-development")
        spark.sparkContext.setLogLevel("WARN")
        result = run_stage(spark, args)
        print(f"PASS: development history/popularity; output={result['output_uri']}")
        return 0
    except Exception as exc:
        print(f"History/popularity failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
