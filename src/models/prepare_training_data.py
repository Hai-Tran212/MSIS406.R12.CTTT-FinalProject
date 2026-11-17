"""Publish a validated local or GCS development preparation attempt.

Intuition: a completed manifest is a receipt for verified outputs, not a promise
that a Spark write probably worked. A failed attempt must never replace a receipt.

Schema: input is M1's completed bronze_to_silver manifest plus its date-partitioned
Silver directory. Outputs are five Parquet tables and an ML-specific manifest.
Pipeline: validate metadata -> select development files -> verify selected bytes
-> prepare Spark frames -> write once -> read back -> publish the manifest last.

Final-test isolation happens before spark.read: only permitted partition paths
are opened or hashed. The CLI defaults to local I/O; GCS requires explicit
opt-in. There is no final-test mode.
"""

import argparse
from datetime import date, datetime, time as midnight, timedelta, timezone
import math
import re
import sys
import time

from common.data_contract import load_contract
from models.artifacts import GCSPath, artifact_path, check_execution
from common.manifest import validate_manifest
from common.spark import create_stage_spark
from common.storage import (
    attempt_path,
    file_reference,
    output_references,
    read_json,
    write_json,
)
from models.preparation import (
    OUTPUT_COUNTS,
    OUTPUT_SCHEMAS,
    prepare_development,
    validate_readback,
)
from models.protocol import load_protocol, utc_timestamp


def development_inputs(input_uri, manifest_uri, protocol):
    """Select immutable files before reading; a later DataFrame filter is too late.

    Only directory names and upstream metadata are inspected for final partitions.
    Their file contents, checksums and source raw CSVs are never read by this route.
    """
    root, manifest_path = artifact_path(input_uri), artifact_path(manifest_uri)
    if manifest_path.suffix != ".json":
        raise ValueError("upstream manifest must be a JSON metadata file")
    source = read_json(manifest_path.as_posix())
    validate_manifest(source)  # Metadata/count reconciliation only; no upstream I/O.
    if (
        source["stage"] != "bronze_to_silver"
        or source["contract_version"] != protocol["silver_contract_version"]
    ):
        raise ValueError("input must be a compatible completed M1 Silver manifest")
    if root != artifact_path(source["output_uri"]) / "silver":
        raise ValueError("input must resolve the upstream manifest's Silver directory")
    start = utc_timestamp(protocol["windows"]["development_train"]["start"])
    end = utc_timestamp(protocol["windows"]["development_holdout"]["end"])
    if start.time() != midnight(0) or end.time() != midnight(0):
        raise ValueError("partition-safe development bounds must be UTC midnight")

    def selected(path):
        relative = path.relative_to(root)
        if len(relative.parts) != 2 or not relative.parts[0].startswith("event_date="):
            raise ValueError("Silver requires event_date=YYYY-MM-DD Parquet partitions")
        day = date.fromisoformat(relative.parts[0].split("=", 1)[1])
        return start.date() <= day < end.date()

    declared = {}
    for reference in source["output_checksums"]:
        path = artifact_path(reference["uri"])
        if path.is_relative_to(root) and selected(path):
            if path in declared:
                raise ValueError("duplicate upstream Silver file reference")
            declared[path] = reference
    # List only allowed GCS partitions; final objects are never opened or hashed.
    roots = [root]
    if isinstance(root, GCSPath):
        roots = [
            root / f"event_date={start.date() + timedelta(days=offset)}"
            for offset in range((end.date() - start.date()).days)
        ]
    inventory = {
        path.resolve()
        for prefix in roots
        for path in prefix.rglob("*.parquet")
        if selected(path.resolve())
    }
    if not declared or set(declared) != inventory:
        raise ValueError(
            "development files are missing or differ from the upstream manifest"
        )
    references = []
    for path, expected in sorted(declared.items()):
        actual = file_reference(path.as_posix())
        if any(actual[name] != expected[name] for name in ("sha256", "bytes")):
            raise ValueError("development input checksum/size mismatch")
        references.append(actual)
    return root, references, file_reference(manifest_path.as_posix())


def validate_preparation_manifest(manifest):
    """Validate this ML receipt independently of the M1-only manifest validator.

    Content/schema checks belong to the Spark read-back step. This check verifies
    metadata, count relationships, artifact coverage and all recorded bytes.
    It rechecks selected development inputs, never the upstream final partitions.
    """
    if (
        manifest.get("status") != "completed"
        or manifest.get("stage") != "ml_preparation"
        or manifest.get("mode") != "development"
    ):
        raise ValueError("expected a completed development ML preparation manifest")
    for key in ("run_id", "attempt_id"):
        if not isinstance(manifest.get(key), str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.-]*", manifest[key]
        ):
            raise ValueError(f"invalid {key}")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", manifest.get("code_sha", "")):
        raise ValueError("code_sha must be a full Git SHA")
    for key in ("protocol_version", "contract_version"):
        if not isinstance(manifest.get(key), str) or not manifest[key]:
            raise ValueError(f"{key} is required")
    if manifest.get("final_test_data_read") is not False:
        raise ValueError("development cannot claim final-test access")
    counts = manifest["counts"]
    required = set(OUTPUT_COUNTS.values()) | {
        "input_silver_events",
        "train_events",
        "development_holdout_events",
        "weighted_train_events",
        "distinct_purchase_pairs",
        "cold_user_pairs",
        "cold_item_pairs",
        "both_cold_pairs",
        "eligible_pairs",
        "raw_label_users",
        "excluded_label_users",
    }
    if not required.issubset(counts) or any(
        type(value) is not int or value < 0 for value in counts.values()
    ):
        raise ValueError("preparation counts must be nonnegative integers")
    if (
        counts["input_silver_events"]
        != counts["train_events"] + counts["development_holdout_events"]
    ):
        raise ValueError("development input count does not reconcile with the split")
    if not counts["train_interactions"] or not counts["evaluation_users"]:
        raise ValueError("preparation requires interactions and evaluation users")
    if not (
        counts["train_interactions"]
        <= counts["weighted_train_events"]
        <= counts["train_events"]
        and counts["evaluation_users"] <= counts["eligible_pairs"]
        and counts["evaluation_users"] + counts["excluded_label_users"]
        == counts["raw_label_users"]
        and counts["eligible_pairs"]
        == counts["distinct_purchase_pairs"]
        - counts["cold_user_pairs"]
        - counts["cold_item_pairs"]
        + counts["both_cold_pairs"]
    ):
        raise ValueError("preparation eligibility/count relationships do not reconcile")
    duration = manifest["duration_seconds"]
    if (
        type(duration) not in (int, float)
        or not math.isfinite(duration)
        or duration < 0
    ):
        raise ValueError("duration must be finite and nonnegative")
    protocol = load_protocol(artifact_path(manifest["config"]["uri"]))
    expected_selection = {
        "start": protocol["windows"]["development_train"]["start"],
        "end": protocol["windows"]["development_holdout"]["end"],
    }
    if (
        manifest["input_selection"] != expected_selection
        or manifest["protocol_version"] != protocol["protocol_version"]
        or manifest["contract_version"] != protocol["silver_contract_version"]
    ):
        raise ValueError(
            "manifest selection/version differs from the development protocol"
        )
    if manifest["k_effective"] != min(protocol["k"], counts["train_items"]):
        raise ValueError("effective K differs from the frozen candidate catalog")
    root = artifact_path(manifest["output_uri"])
    if set(manifest["outputs"]) != set(OUTPUT_SCHEMAS):
        raise ValueError("all five preparation tables are required")
    for name, output in manifest["outputs"].items():
        if (
            artifact_path(output["uri"]) != root / name
            or output["schema"] != OUTPUT_SCHEMAS[name]
            or output["rows"] != counts[OUTPUT_COUNTS[name]]
        ):
            raise ValueError(f"invalid output declaration: {name}")
    covered, recorded_paths = set(), []
    for reference in manifest["output_checksums"]:
        path = artifact_path(reference["uri"])
        if (
            not path.is_relative_to(root)
            or len(path.relative_to(root).parts) != 2
            or path.suffix != ".parquet"
        ):
            raise ValueError("output checksum must name an attempt's Parquet data file")
        covered.add(path.relative_to(root).parts[0])
        recorded_paths.append(path)
    inventory = {path.resolve() for path in root.rglob("*.parquet")}
    if (
        len(recorded_paths) != len(set(recorded_paths))
        or set(recorded_paths) != inventory
    ):
        raise ValueError("output Parquet inventory differs from the manifest")
    if (
        covered != set(OUTPUT_SCHEMAS)
        or not manifest["input_sources"]
        or not manifest["input_manifests"]
    ):
        raise ValueError("manifest needs complete input/output references")
    if len(manifest["input_manifests"]) != 1:
        raise ValueError("preparation requires one upstream Silver manifest")
    upstream = manifest["input_manifests"][0]
    source = read_json(artifact_path(upstream["uri"]).as_posix())
    _, selected, checked_upstream = development_inputs(
        artifact_path(source["output_uri"]) / "silver", upstream["uri"], protocol
    )
    if manifest["input_sources"] != selected or upstream != checked_upstream:
        raise ValueError(
            "manifest input references differ from the development selection"
        )
    expected_configs = {
        artifact_path(protocol[name]) for name in ("silver_contract", "shared_config")
    }
    if {
        artifact_path(ref["uri"]) for ref in manifest["supporting_configs"]
    } != expected_configs:
        raise ValueError("supporting configs differ from the protocol")
    references = (
        manifest["supporting_configs"]
        + [manifest["config"]]
        + manifest["output_checksums"]
    )
    for reference in references:
        actual = file_reference(artifact_path(reference["uri"]).as_posix())
        if (
            actual["sha256"] != reference["sha256"]
            or actual["bytes"] != reference["bytes"]
        ):
            raise ValueError("preparation checksum/size mismatch")


def run_stage(spark, args):
    """Write into a new attempt and publish only after all five tables read back."""
    started = time.monotonic()
    check_execution(args, spark.sparkContext.master)
    protocol = load_protocol(args.config)
    contract = load_contract(protocol["silver_contract"])
    config_ref = file_reference(artifact_path(args.config).as_posix())
    supporting_configs = [
        file_reference(artifact_path(path).as_posix())
        for path in (protocol["silver_contract"], protocol["shared_config"])
    ]
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.code_sha):
        raise ValueError("code_sha must be a full Git SHA")
    output = artifact_path(
        attempt_path(args.output, args.run_id, "ml_preparation", args.attempt_id)
    )
    input_root = artifact_path(args.input)
    if output.is_relative_to(input_root) or input_root.is_relative_to(output):
        raise ValueError("input and output attempt must not overlap")
    if output.exists():
        raise FileExistsError(
            "preparation attempt already exists; use a new attempt_id"
        )
    root, inputs, upstream = development_inputs(
        args.input, args.input_manifest, protocol
    )
    events = spark.read.option("basePath", root.as_posix()).parquet(
        *[row["uri"] for row in inputs]
    )
    output.mkdir(parents=True, exist_ok=False)
    with prepare_development(events, protocol, contract) as (frames, counts):
        for name, frame in frames.items():
            frame.write.mode("errorifexists").parquet((output / name).as_posix())
        read_back = {
            name: spark.read.parquet((output / name).as_posix()) for name in frames
        }
        validate_readback(read_back, frames, counts)
        manifest = {
            "status": "completed",
            "stage": "ml_preparation",
            "mode": "development",
            "run_id": args.run_id,
            "attempt_id": args.attempt_id,
            "code_sha": args.code_sha,
            "protocol_version": protocol["protocol_version"],
            "protocol_status": protocol["status"],
            "contract_version": contract["contract_version"],
            "input_manifests": [upstream],
            "input_sources": inputs,
            "config": config_ref,
            "supporting_configs": supporting_configs,
            "input_selection": {
                "start": protocol["windows"]["development_train"]["start"],
                "end": protocol["windows"]["development_holdout"]["end"],
            },
            "final_test_data_read": False,
            "output_uri": output.as_posix(),
            "outputs": {
                name: {
                    "uri": (output / name).as_posix(),
                    "rows": counts[OUTPUT_COUNTS[name]],
                    "schema": OUTPUT_SCHEMAS[name],
                }
                for name in frames
            },
            "output_checksums": output_references(output.as_posix()),
            "counts": counts,
            "k_effective": min(protocol["k"], counts["train_items"]),
            "runtime": {"spark": spark.version, "timezone": "UTC"},
            "created_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": time.monotonic() - started,
        }
        validate_preparation_manifest(manifest)
        write_json((output / "manifest.json").as_posix(), manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", required=True, help="local partitioned Silver directory"
    )
    parser.add_argument(
        "--input-manifest", required=True, help="completed M1 Silver manifest"
    )
    parser.add_argument("--output", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument(
        "--code-sha",
        required=True,
        help="full Git SHA; commit source before a reproducible handoff",
    )
    parser.add_argument("--storage", choices=("local", "gcs"), default="local")
    args = parser.parse_args(argv)
    spark = None
    try:
        # Reject remote paths before starting Spark or resolving any credentials.
        check_execution(args)
        spark = create_stage_spark("ml-development-preparation")
        spark.sparkContext.setLogLevel("WARN")
        manifest = run_stage(spark, args)
        print(
            f"PASS: development preparation; counts={manifest['counts']}; "
            f"output={manifest['output_uri']}"
        )
        return 0
    except Exception as exc:
        print(f"ML preparation failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
