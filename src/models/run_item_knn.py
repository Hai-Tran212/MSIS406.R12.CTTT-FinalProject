"""Create-only development ItemKNN stage with persisted-statistics read-back."""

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
from models.history_popularity import check_workload
from models.item_knn import (
    TABLE_SCHEMAS,
    fit_item_knn,
    load_item_knn_config,
    training_statistics,
    score_statistics,
)
from models.popularity import fit_popularity, load_popularity_config
from models.preparation import OUTPUT_COUNTS, OUTPUT_SCHEMAS
from models.protocol import load_protocol
from models.ranking import evaluate_ranking


STAGE = "item_knn_development"
TABLE_COUNTS = {
    "item_support": "candidate_items",
    "item_scores": "candidate_items",
    "item_cooccurrences": "graph_edges",
    "neighbors": "retained_neighbors",
    "recommendation_diagnostics": "recommendation_entries",
    "predictions": "generated_users",
    "per_user_metrics": "evaluation_users",
}


def implementation_references():
    root = Path(__file__).resolve().parent
    return [
        file_reference((root / name).as_posix())
        for name in ("item_knn.py", "run_item_knn.py", "read_item_knn.py")
    ]


def configuration(path):
    ref = file_reference(artifact_path(path).as_posix())
    config = load_item_knn_config(ref["uri"])
    protocol_ref = file_reference(
        artifact_path(config["evaluation_protocol"]).as_posix()
    )
    protocol = load_protocol(protocol_ref["uri"])
    pop_ref = file_reference(artifact_path(config["popularity_config"]).as_posix())
    pop = load_popularity_config(pop_ref["uri"])
    if artifact_path(pop["evaluation_protocol"]) != artifact_path(protocol_ref["uri"]):
        raise ValueError("ItemKNN and popularity must use the identical protocol")
    return ref, config, protocol_ref, protocol, pop_ref


def frozen_counts(source, protocol, config):
    counts = {
        "train_users": source["counts"]["train_users"],
        "train_interactions": source["counts"]["train_interactions"],
        "candidate_items": source["counts"]["train_items"],
        "evaluation_users": source["counts"]["evaluation_users"],
        "generated_users": source["counts"]["evaluation_users"],
        "missing_prediction_users": 0,
    }
    m = check_workload(
        counts["train_interactions"],
        counts["evaluation_users"],
        counts["candidate_items"],
        protocol["k"],
        config["limits"],
    )
    counts.update(
        candidate_pairs=counts["evaluation_users"] * counts["candidate_items"],
        fallback_pairs=counts["evaluation_users"] * m,
        recommendation_entries=counts["evaluation_users"] * m,
    )
    return counts, m


def validate_item_knn_manifest(manifest):
    check_manifest_access(manifest, "local")
    if (
        manifest.get("status") != "completed"
        or manifest.get("stage") != STAGE
        or manifest.get("mode") != "development"
        or manifest.get("generation_scope") != "evaluation_users"
        or manifest.get("final_test_data_read") is not False
    ):
        raise ValueError("expected a completed development ItemKNN manifest")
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
    ref, config, protocol_ref, protocol, pop_ref = configuration(
        manifest["config"]["uri"]
    )
    expected_identity = {
        "config": ref,
        "protocol": protocol_ref,
        "popularity_config": pop_ref,
        "method_version": config["method_version"],
        "method_status": config["status"],
        "protocol_version": protocol["protocol_version"],
        "protocol_status": protocol["status"],
        "implementation_files": implementation_references(),
    }
    if any(manifest.get(k) != v for k, v in expected_identity.items()):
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
    expected, m = frozen_counts(source, protocol, config)
    counts = manifest["counts"]
    dynamic = {
        "graph_edges",
        "retained_neighbors",
        "cooccurrence_rows",
        "expansion_rows",
    }
    if (
        set(counts) != set(expected) | dynamic
        or any(counts.get(k) != v for k, v in expected.items())
        or any(type(v) is not int or v < 0 for v in counts.values())
        or counts["graph_edges"] > counts["cooccurrence_rows"]
        or counts["retained_neighbors"] > counts["expansion_rows"]
        or counts["cooccurrence_rows"] > config["limits"]["max_cooccurrence_rows"]
        or counts["expansion_rows"] > config["limits"]["max_expansion_rows"]
    ):
        raise ValueError("ItemKNN counts differ from frozen workload")
    root = artifact_path(manifest["output_uri"])
    if artifact_path(manifest["metrics"]["uri"]) != root / "metrics.json":
        raise ValueError("metrics must belong to output attempt")
    if file_reference(manifest["metrics"]["uri"]) != manifest["metrics"]:
        raise ValueError("metrics checksum mismatch")
    report = read_json(manifest["metrics"]["uri"])
    if (
        report["k_requested"] != protocol["k"]
        or report["k_effective"] != m
        or any(
            report[k] != counts[k]
            for k in (
                "candidate_items",
                "evaluation_users",
                "generated_users",
                "missing_prediction_users",
            )
        )
    ):
        raise ValueError("metrics differ from frozen counts/K")
    for key in ("map_at_k", "recall_at_k", "catalog_coverage_at_k"):
        v = report[key]
        if type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1:
            raise ValueError("ranking metrics must be finite and in [0, 1]")
    if set(manifest["outputs"]) != set(TABLE_SCHEMAS):
        raise ValueError("all seven ItemKNN tables are required")
    for name, output in manifest["outputs"].items():
        if (
            artifact_path(output["uri"]) != root / name
            or output["schema"] != TABLE_SCHEMAS[name]
            or output["rows"] != counts[TABLE_COUNTS[name]]
        ):
            raise ValueError(f"invalid output declaration: {name}")
    refs = output_references(root.as_posix())
    if refs != manifest["output_checksums"] or {
        artifact_path(r["uri"]).relative_to(root).parts[0] for r in refs
    } != set(TABLE_SCHEMAS):
        raise ValueError("output inventory/checksums differ from manifest")


def compare_frames(actual, expected, name):
    if (
        actual.exceptAll(expected.select(actual.columns)).limit(1).count()
        or expected.exceptAll(actual.select(expected.columns)).limit(1).count()
    ):
        raise ValueError(f"persisted {name} differs from reconstruction")


def read_back(spark, manifest):
    validate_item_knn_manifest(manifest)
    source = read_json(manifest["input_manifests"][0]["uri"])
    config = load_item_knn_config(manifest["config"]["uri"])
    protocol = load_protocol(manifest["protocol"]["uri"])
    cached = []

    def cache(frame):
        cached.append(frame.persist())
        return cached[-1]

    try:
        frames = {}
        for name, schema in TABLE_SCHEMAS.items():
            frame = cache(spark.read.parquet(manifest["outputs"][name]["uri"]))
            if (
                dict(frame.dtypes) != schema
                or frame.count() != manifest["outputs"][name]["rows"]
            ):
                raise ValueError(f"persisted schema/count mismatch: {name}")
            frames[name] = frame
        inputs = {
            name: cache(spark.read.parquet(source["outputs"][name]["uri"]))
            for name in (
                "train_interactions",
                "item_mapping",
                "evaluation_users",
                "development_labels",
            )
        }
        support, cooc, rows = training_statistics(
            inputs["train_interactions"], config["limits"]
        )
        scores, _ = fit_popularity(
            inputs["train_interactions"],
            inputs["item_mapping"],
            inputs["evaluation_users"],
            protocol["k"],
        )
        for name, expected in (
            ("item_support", support),
            ("item_cooccurrences", cooc),
            ("item_scores", scores),
        ):
            compare_frames(frames[name], expected, name)
        recreated, expansion = score_statistics(
            inputs["train_interactions"],
            inputs["item_mapping"],
            inputs["evaluation_users"],
            frames["item_support"],
            frames["item_cooccurrences"],
            frames["item_scores"],
            read_json(manifest["metrics"]["uri"])["k_effective"],
            config,
            cache,
        )
        if (
            rows != manifest["counts"]["cooccurrence_rows"]
            or expansion != manifest["counts"]["expansion_rows"]
        ):
            raise ValueError("workload counts differ from statistics")
        for name, expected in recreated.items():
            compare_frames(frames[name], expected, name)
        per_user, report = evaluate_ranking(
            frames["predictions"],
            inputs["development_labels"],
            inputs["evaluation_users"],
            inputs["item_mapping"],
            protocol["k"],
        )
        if (
            per_user.filter(f"recommendation_count != {report['k_effective']}")
            .limit(1)
            .count()
        ):
            raise ValueError("ItemKNN must generate complete top-K for every user")
        expected_report = read_json(manifest["metrics"]["uri"])
        for key, value in expected_report.items():
            if isinstance(value, float):
                if not math.isclose(report[key], value, rel_tol=0, abs_tol=1e-12):
                    raise ValueError(f"recomputed metric differs: {key}")
            elif report[key] != value:
                raise ValueError(f"recomputed diagnostic differs: {key}")
        compare_frames(frames["per_user_metrics"], per_user, "per_user_metrics")
        validate_item_knn_manifest(manifest)
        return report
    finally:
        for frame in reversed(cached):
            frame.unpersist()


def run_stage(spark, args):
    started = time.monotonic()
    check_execution(args, spark.sparkContext.master)
    if getattr(args, "storage", "local") != "local":
        raise ValueError("ItemKNN is a local development extension")
    ref, config, protocol_ref, protocol, pop_ref = configuration(args.config)
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.code_sha):
        raise ValueError("code_sha must be a full Git SHA")
    root = artifact_path(attempt_path(args.output, args.run_id, STAGE, args.attempt_id))
    input_root = artifact_path(args.input)
    if root.is_relative_to(input_root) or input_root.is_relative_to(root):
        raise ValueError("input and output attempt must not overlap")
    if root.exists():
        raise FileExistsError("attempt already exists; use a new attempt_id")
    header = read_json(artifact_path(args.input_manifest).as_posix())
    frozen_counts(
        header, protocol, config
    )  # reject metadata budget before opening payload
    upstream = file_reference(artifact_path(args.input_manifest).as_posix())
    source = preparation_input(args.input_manifest, input_root, protocol_ref)
    inputs = {}
    try:
        for name, schema in OUTPUT_SCHEMAS.items():
            frame = spark.read.parquet(source["outputs"][name]["uri"]).persist()
            inputs[name] = frame
            if (
                dict(frame.dtypes) != schema
                or frame.count() != source["counts"][OUTPUT_COUNTS[name]]
            ):
                raise ValueError(f"preparation schema/count mismatch: {name}")
        with fit_item_knn(
            inputs["train_interactions"],
            inputs["item_mapping"],
            inputs["evaluation_users"],
            protocol["k"],
            config,
        ) as (frames, workload):
            per_user, report = evaluate_ranking(
                frames["predictions"],
                inputs["development_labels"],
                inputs["evaluation_users"],
                inputs["item_mapping"],
                protocol["k"],
            )
            frames["per_user_metrics"] = per_user
            counts, _ = frozen_counts(source, protocol, config)
            counts.update(
                workload,
                graph_edges=frames["item_cooccurrences"].count(),
                retained_neighbors=frames["neighbors"].count(),
            )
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
                "implementation_files": implementation_references(),
                "method_version": config["method_version"],
                "method_status": config["status"],
                "protocol_version": protocol["protocol_version"],
                "protocol_status": protocol["status"],
                "contract_version": source["contract_version"],
                "input_uri": input_root.as_posix(),
                "input_manifests": [upstream],
                "config": ref,
                "protocol": protocol_ref,
                "popularity_config": pop_ref,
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
                        "spark.driver.memory"
                    ),
                    "shuffle_partitions": spark.conf.get(
                        "spark.sql.shuffle.partitions"
                    ),
                },
                "created_at": datetime.now(timezone.utc).isoformat(),
                "duration_seconds": 0.0,
            }
        read_back(spark, manifest)
        manifest["duration_seconds"] = time.monotonic() - started
        write_json((root / "manifest.json").as_posix(), manifest)
        return manifest
    finally:
        for frame in inputs.values():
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
        spark = create_local_spark("item-knn-development")
        spark.sparkContext.setLogLevel("WARN")
        result = run_stage(spark, args)
        print(f"PASS: development ItemKNN; output={result['output_uri']}")
        return 0
    except Exception as exc:
        print(f"ItemKNN failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
