"""Publish a local M2-to-M3 development handoff from one completed comparison.

Intuition: a version names an immutable bundle, not a claim that ALS won model
selection. Bind the ALS receipt, export config and code SHA to both raw-ID tables.
Schema: input is an als_development receipt whose parent owns the ID mappings;
outputs are top_k_serving/, popularity_fallback/ and manifest.json.
Pipeline: verify one provenance chain -> translate -> write a new attempt ->
read back -> recheck identities -> publish. M3 activation is outside this stage.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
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
from models.development_io import validate_outputs
from models.prepare_training_data import local_path
from models.protocol import load_protocol
from models.run_als import validate_als_manifest
from models.serving_export import (
    TABLE_SCHEMAS,
    build_serving_tables,
    load_export_config,
)


def export_version(source_ref, config_ref, code_sha):
    """Use complete byte identities; retries of the same bundle retain its version."""
    payload = {
        "comparison_sha256": source_ref["sha256"],
        "export_config_sha256": config_ref["sha256"],
        "export_code_sha": code_sha,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return "dev-" + hashlib.sha256(encoded).hexdigest()


def comparison_input(path, root, protocol_ref):
    source = read_json(local_path(path).as_posix())
    validate_als_manifest(source)
    if (
        local_path(source["output_uri"]) != local_path(root)
        or source["protocol"] != protocol_ref
    ):
        raise ValueError("export must use the comparison's exact root and protocol")
    preparation = read_json(local_path(source["input_manifests"][0]["uri"]).as_posix())
    return source, preparation


def validate_serving_manifest(manifest):
    """Check delivered metadata/bytes without opening the producer's training data.

    Input/config identities remain recorded claims here; the producer rechecks
    their actual bytes before publication. M3 checks the delivered files plus
    validate_serving_tables, then records its own consumer acceptance separately.
    """
    if (
        (manifest.get("status"), manifest.get("stage"), manifest.get("mode"))
        != ("completed", "serving_export", "development")
        or manifest.get("final_test_data_read") is not False
        or manifest.get("consumer_acceptance") != "pending"
    ):
        raise ValueError("expected a completed development serving export manifest")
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
    for key in (
        "export_contract_version",
        "silver_contract_version",
        "protocol_version",
    ):
        if not isinstance(manifest.get(key), str) or not manifest[key].strip():
            raise ValueError(f"{key} is required")
    if manifest.get("export_status") != "pending_consumer_review":
        raise ValueError("development export remains pending consumer review")
    if len(manifest["input_manifests"]) != 1:
        raise ValueError("one completed ALS comparison is required")
    upstream = manifest["input_manifests"][0]
    for reference in (upstream, manifest["config"], manifest["protocol"]):
        if (
            not isinstance(reference.get("uri"), str)
            or not reference["uri"]
            or not re.fullmatch(r"[0-9a-f]{64}", reference.get("sha256", ""))
            or type(reference.get("bytes")) is not int
            or reference["bytes"] < 0
        ):
            raise ValueError(
                "export references need a URI, full checksum and byte size"
            )
    if manifest["model_version"] != export_version(
        upstream, manifest["config"], manifest["code_sha"]
    ):
        raise ValueError("model_version is not bound to this input/config/code bundle")
    counts = manifest["counts"]
    if any(type(value) is not int or value < 0 for value in counts.values()):
        raise ValueError("export counts must be nonnegative integers")
    if (
        counts["served_users"] != counts["generation_users"]
        or not counts["served_users"]
        or counts["fallback_versions"] != 1
        or not counts["candidate_items"]
        or type(manifest["k_requested"]) is not int
        or manifest["k_requested"] < 1
        or manifest["k_effective"]
        != min(manifest["k_requested"], counts["candidate_items"])
    ):
        raise ValueError("export population/catalog/K counts do not reconcile")
    root = local_path(manifest["output_uri"])
    if set(manifest["outputs"]) != set(TABLE_SCHEMAS):
        raise ValueError("both serving and global fallback outputs are required")
    for name, output in manifest["outputs"].items():
        rows = counts["served_users"] if name == "top_k_serving" else 1
        if (
            local_path(output["uri"]) != root / name
            or output["schema"] != TABLE_SCHEMAS[name]
            or output["rows"] != rows
        ):
            raise ValueError(f"invalid export output declaration: {name}")
    if output_references(root.as_posix()) != manifest["output_checksums"]:
        raise ValueError("serving output inventory/checksums differ")
    covered = {
        local_path(ref["uri"]).relative_to(root).parts[0]
        for ref in manifest["output_checksums"]
    }
    if covered != set(TABLE_SCHEMAS):
        raise ValueError("serving checksums must cover both tables")


def verify_export_provenance(manifest):
    """Producer-only gate: recheck upstream/config bytes after all export I/O."""
    config = load_export_config(local_path(manifest["config"]["uri"]))
    protocol_ref = file_reference(local_path(config["evaluation_protocol"]).as_posix())
    protocol = load_protocol(protocol_ref["uri"])
    upstream = manifest["input_manifests"][0]
    source, preparation = comparison_input(
        upstream["uri"], manifest["input_uri"], protocol_ref
    )
    if (
        manifest["protocol"] != protocol_ref
        or manifest["export_contract_version"] != config["export_contract_version"]
        or manifest["export_status"] != config["status"]
        or manifest["protocol_version"] != protocol["protocol_version"]
        or manifest["silver_contract_version"] != source["contract_version"]
        or manifest["counts"]["generation_users"]
        != preparation["counts"]["train_users"]
        or manifest["counts"]["candidate_items"] != preparation["counts"]["train_items"]
        or manifest["k_requested"] != protocol["k"]
    ):
        raise ValueError("export differs from the verified preparation/config scope")
    for reference in (upstream, manifest["config"]):
        if file_reference(local_path(reference["uri"]).as_posix()) != reference:
            raise ValueError("serving input/config checksum mismatch")


def run_stage(spark, args):
    started = time.monotonic()
    if not spark.sparkContext.master.startswith("local"):
        raise ValueError("serving export currently supports local Spark only")
    config_ref = file_reference(local_path(args.config).as_posix())
    config = load_export_config(args.config)
    protocol_ref = file_reference(local_path(config["evaluation_protocol"]).as_posix())
    protocol = load_protocol(protocol_ref["uri"])
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.code_sha):
        raise ValueError("code_sha must be a full Git SHA")
    root = local_path(
        attempt_path(args.output, args.run_id, "serving_export", args.attempt_id)
    )
    input_root = local_path(args.input)
    if root.exists():
        raise FileExistsError("export attempt already exists; use a new attempt_id")
    upstream = file_reference(local_path(args.input_manifest).as_posix())
    source, preparation = comparison_input(
        args.input_manifest, input_root, protocol_ref
    )
    for parent in (input_root, local_path(preparation["output_uri"])):
        if root.is_relative_to(parent) or parent.is_relative_to(root):
            raise ValueError("export output must not overlap comparison or preparation")
    version = export_version(upstream, config_ref, args.code_sha)
    cached = []

    def cache(frame):
        cached.append(frame.persist())
        return cached[-1]

    try:
        # Only predictions and mappings are read by Spark; no fitting or label scan.
        primary = cache(spark.read.parquet(source["outputs"]["als_predictions"]["uri"]))
        popularity = cache(
            spark.read.parquet(source["outputs"]["popularity_predictions"]["uri"])
        )
        mappings = {
            name: cache(spark.read.parquet(preparation["outputs"][name]["uri"]))
            for name in ("user_mapping", "item_mapping")
        }
        frames = {
            name: cache(frame)
            for name, frame in build_serving_tables(
                primary,
                popularity,
                mappings["user_mapping"],
                mappings["item_mapping"],
                protocol["k"],
                version,
            ).items()
        }
        root.mkdir(parents=True, exist_ok=False)
        for name, frame in frames.items():
            frame.write.mode("errorifexists").parquet((root / name).as_posix())
        outputs = validate_outputs(spark, root, frames)
        manifest = {
            "status": "completed",
            "stage": "serving_export",
            "mode": "development",
            "run_id": args.run_id,
            "attempt_id": args.attempt_id,
            "code_sha": args.code_sha,
            "export_contract_version": config["export_contract_version"],
            "export_status": config["status"],
            "protocol_version": protocol["protocol_version"],
            "silver_contract_version": source["contract_version"],
            "consumer_acceptance": "pending",
            "final_test_data_read": False,
            "model_version": version,
            "k_requested": protocol["k"],
            "k_effective": min(protocol["k"], preparation["counts"]["train_items"]),
            "input_uri": input_root.as_posix(),
            "input_manifests": [upstream],
            "config": config_ref,
            "protocol": protocol_ref,
            "output_uri": root.as_posix(),
            "outputs": outputs,
            "output_checksums": output_references(root.as_posix()),
            "counts": {
                "generation_users": preparation["counts"]["train_users"],
                "served_users": outputs["top_k_serving"]["rows"],
                "fallback_versions": outputs["popularity_fallback"]["rows"],
                "candidate_items": preparation["counts"]["train_items"],
            },
            "runtime": {
                "spark": spark.version,
                "timezone": spark.conf.get("spark.sql.session.timeZone"),
            },
            "created_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": time.monotonic() - started,
        }
        verify_export_provenance(manifest)
        validate_serving_manifest(manifest)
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
    args = parser.parse_args(argv)
    spark = None
    try:
        for path in (args.input, args.input_manifest, args.output, args.config):
            local_path(path)
        if not os.environ.get("SPARK_MASTER", "local[*]").startswith("local"):
            raise ValueError("serving export currently supports local Spark only")
        spark = create_stage_spark("raw-id-serving-export")
        spark.sparkContext.setLogLevel("WARN")
        manifest = run_stage(spark, args)
        print(
            f"PASS: development serving export; version={manifest['model_version']}; "
            f"output={manifest['output_uri']}"
        )
        return 0
    except Exception as exc:
        print(f"Serving export failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
