"""Bridge M1's single ML stage to M2's existing development pipeline.

Intuition: orchestration should not change the experiment. Keep preparation,
comparison and serving receipts intact, then publish one outer receipt that M1
can validate/reuse. All child artifacts live inside that outer immutable attempt.

Schema: input is a completed M1 Silver manifest and its Silver directory. The
outer stage=ml manifest has shared metadata, config/file/package identities,
child manifest references, distinct population counts and raw serving outputs.
Pipeline: check one config graph -> prepare -> compare -> export -> verify all
children and bytes -> publish last. Validator mode needs no Spark session.
"""

import argparse
from datetime import datetime, timezone
import re
import sys
import time
from types import SimpleNamespace

from common.config import load_yaml
from common.manifest import validate_artifacts, validate_stage_metadata
from common.spark import create_stage_spark
from common.storage import attempt_path, file_reference, read_json, write_json
from models import export_serving, prepare_training_data, run_als
from models.als import load_als_config
from models.popularity import load_popularity_config
from models.artifacts import artifact_path, check_execution, check_manifest_access
from models.protocol import load_protocol
from models.serving_export import load_export_config


CHILD_STAGES = {
    "preparation": "ml_preparation",
    "comparison": "als_development",
    "serving": "serving_export",
}


def load_components(path):
    """Follow one config graph; reject mismatched protocols before starting work."""
    settings = load_yaml(path, ("evaluation_protocol", "als_config", "export_config"))
    if (
        settings.get("mode") != "development"
        or settings.get("status") not in {"pending_consumer_review", "accepted"}
        or not isinstance(settings.get("contract_version"), str)
        or not settings["contract_version"].strip()
    ):
        raise ValueError("unsupported local ML pipeline config")
    protocol = load_protocol(artifact_path(settings["evaluation_protocol"]))
    als = load_als_config(artifact_path(settings["als_config"]))
    if als.get("generation_scope", "all_train_users") != "all_train_users":
        raise ValueError(
            "serving pipeline requires all-train generation; use direct comparison"
        )
    popularity = load_popularity_config(artifact_path(als["popularity_config"]))
    export = load_export_config(artifact_path(settings["export_config"]))
    expected = artifact_path(settings["evaluation_protocol"])
    if any(
        artifact_path(component["evaluation_protocol"]) != expected
        for component in (als, popularity, export)
    ):
        raise ValueError("all ML components must reference the same protocol")
    paths = [
        settings["evaluation_protocol"],
        protocol["shared_config"],
        protocol["silver_contract"],
        settings["als_config"],
        als["popularity_config"],
        settings["export_config"],
    ]
    files = [file_reference(str(path)) for path in dict.fromkeys(paths)]
    return settings, protocol, files


def artifact_paths(root):
    """Include child metadata/model files; exclude only the outer receipt and CRCs."""
    paths = []
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if (
            not path.is_file()
            or path == root / "manifest.json"
            or any(part.startswith(".") for part in relative.parts)
        ):
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(root):
            raise ValueError("ML artifacts must remain inside their own attempt")
        paths.append(resolved)
    return paths


def population_counts(preparation, comparison, serving):
    """Training, evaluation and serving populations are different denominators."""
    counts = preparation["counts"]
    metrics = read_json(comparison["metrics"]["uri"])["als"]
    return {
        "development_silver_events": counts["input_silver_events"],
        "train_events": counts["train_events"],
        "holdout_events": counts["development_holdout_events"],
        **{
            name: counts[name]
            for name in (
                "train_users",
                "train_items",
                "train_interactions",
                "evaluation_users",
                "cold_users",
                "cold_items",
                "excluded_label_users",
            )
        },
        "generated_users": metrics["generated_users"],
        "missing_prediction_users": metrics["missing_prediction_users"],
        **{
            name: serving["counts"][name]
            for name in (
                "generation_users",
                "served_users",
                "fallback_versions",
            )
        },
    }


def validate_ml_manifest(manifest):
    """M1 owner-validator gate: validate the shared envelope and exact child chain.

    This checks recorded byte identities and delegates business receipt checks
    to the existing M2 validators. It never refits a model or opens a Spark
    session, and preparation's validator reads only selected development data.
    """
    validate_stage_metadata(manifest)
    if (
        manifest["stage"] != "ml"
        or manifest.get("mode") != "development"
        or manifest.get("final_test_data_read") is not False
    ):
        raise ValueError("expected a completed development ML runner manifest")
    settings, protocol, files = load_components(manifest["config"]["uri"])
    if (
        manifest["contract_version"] != settings["contract_version"]
        or manifest["input_sources"] != files
        or manifest["protocol_version"] != protocol["protocol_version"]
        or manifest["protocol_status"] != protocol["status"]
    ):
        raise ValueError("ML envelope config/file/protocol identities differ")
    if len(manifest["input_manifests"]) != 1:
        raise ValueError("ML requires exactly one Silver upstream manifest")
    root = artifact_path(manifest["output_uri"])
    if root.parts[-3:] != (
        f"run_id={manifest['run_id']}",
        "stage=ml",
        f"attempt_id={manifest['attempt_id']}",
    ):
        raise ValueError("ML output namespace differs from run/stage/attempt IDs")
    if set(manifest["children"]) != set(CHILD_STAGES):
        raise ValueError("ML requires preparation, comparison and serving receipts")
    if [
        artifact_path(ref["uri"]) for ref in manifest["output_checksums"]
    ] != artifact_paths(root):
        raise ValueError("ML output inventory differs from the completed attempt")
    # This official shared check also enforces config/package/upstream checksums.
    validate_artifacts(manifest)
    children = {}
    for name, stage in CHILD_STAGES.items():
        reference = manifest["children"][name]
        expected = (
            artifact_path(
                attempt_path(
                    (root / "children").as_posix(),
                    manifest["run_id"],
                    stage,
                    manifest["attempt_id"],
                )
            )
            / "manifest.json"
        )
        if (
            artifact_path(reference["uri"]) != expected
            or file_reference(expected.as_posix()) != reference
        ):
            raise ValueError(f"{name}: child identity/namespace differs")
        child = read_json(reference["uri"])
        if any(
            child[key] != manifest[key] for key in ("run_id", "attempt_id", "code_sha")
        ):
            raise ValueError(f"{name}: child run/attempt/code identity differs")
        children[name] = child
    preparation, comparison, serving = (children[name] for name in CHILD_STAGES)
    prepare_training_data.validate_preparation_manifest(preparation)
    run_als.validate_als_manifest(comparison)
    export_serving.validate_serving_manifest(serving)
    export_serving.verify_export_provenance(serving)
    # Preparation normalizes local URIs; the outer receipt preserves runner URIs.
    upstream = manifest["input_manifests"][0]
    normalized_upstream = file_reference(artifact_path(upstream["uri"]).as_posix())
    if (
        preparation["input_manifests"] != [normalized_upstream]
        or comparison["input_manifests"] != [manifest["children"]["preparation"]]
        or serving["input_manifests"] != [manifest["children"]["comparison"]]
    ):
        raise ValueError("ML children do not form one Silver-to-serving chain")
    expected_configs = {
        "preparation": settings["evaluation_protocol"],
        "comparison": settings["als_config"],
        "serving": settings["export_config"],
    }
    for name, path in expected_configs.items():
        if children[name]["config"] != file_reference(artifact_path(path).as_posix()):
            raise ValueError(f"{name}: config differs from ML definition")
    if (
        manifest["counts"] != population_counts(preparation, comparison, serving)
        or manifest["outputs"] != serving["outputs"]
        or manifest["model_version"] != serving["model_version"]
        or manifest["metrics"] != comparison["metrics"]
    ):
        raise ValueError(
            "ML outputs/counts/model version differ from verified children"
        )


def run_stage(spark, args):
    started = time.monotonic()
    check_execution(args, spark.sparkContext.master)
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.code_sha):
        raise ValueError("code_sha must be a full Git SHA")
    if artifact_path(args.input_manifest).suffix != ".json":
        raise ValueError("ML adapter requires a Silver JSON manifest")
    settings, protocol, files = load_components(args.config)
    config_ref = file_reference(str(args.config))
    upstream = file_reference(args.input_manifest)
    package = file_reference(args.python_package) if args.python_package else None
    output_uri = attempt_path(args.output, args.run_id, "ml", args.attempt_id)
    root, input_root = artifact_path(output_uri), artifact_path(args.input)
    if root.is_relative_to(input_root) or input_root.is_relative_to(root):
        raise ValueError("ML input and output attempt must not overlap")
    root.mkdir(parents=True, exist_ok=False)
    child_output = (root / "children").as_posix()

    def child_args(input_uri, input_manifest, config):
        return SimpleNamespace(
            input=input_uri,
            input_manifest=input_manifest,
            output=child_output,
            config=config,
            run_id=args.run_id,
            attempt_id=args.attempt_id,
            code_sha=args.code_sha,
            storage=getattr(args, "storage", "local"),
        )

    preparation = prepare_training_data.run_stage(
        spark,
        child_args(args.input, args.input_manifest, settings["evaluation_protocol"]),
    )
    preparation_ref = file_reference(preparation["output_uri"] + "/manifest.json")
    comparison = run_als.run_stage(
        spark,
        child_args(
            preparation["output_uri"], preparation_ref["uri"], settings["als_config"]
        ),
    )
    comparison_ref = file_reference(comparison["output_uri"] + "/manifest.json")
    serving = export_serving.run_stage(
        spark,
        child_args(
            comparison["output_uri"], comparison_ref["uri"], settings["export_config"]
        ),
    )
    serving_ref = file_reference(serving["output_uri"] + "/manifest.json")
    manifest = {
        "status": "completed",
        "stage": "ml",
        "mode": "development",
        "run_id": args.run_id,
        "attempt_id": args.attempt_id,
        "code_sha": args.code_sha,
        "contract_version": settings["contract_version"],
        "config": config_ref,
        "input_manifests": [upstream],
        "input_sources": files,
        "python_package": package,
        "protocol_version": protocol["protocol_version"],
        "protocol_status": protocol["status"],
        "final_test_data_read": False,
        "output_uri": output_uri,
        "children": {
            "preparation": preparation_ref,
            "comparison": comparison_ref,
            "serving": serving_ref,
        },
        "counts": population_counts(preparation, comparison, serving),
        "outputs": serving["outputs"],
        "model_version": serving["model_version"],
        "metrics": comparison["metrics"],
        "output_checksums": [
            file_reference(path.as_posix()) for path in artifact_paths(root)
        ],
        "runtime": {
            "spark": spark.version,
            "timezone": spark.conf.get("spark.sql.session.timeZone"),
        },
        "created_at": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": time.monotonic() - started,
    }
    validate_ml_manifest(manifest)
    write_json((root / "manifest.json").as_posix(), manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest", help="validate an existing ML receipt without Spark"
    )
    parser.add_argument("--config-uri", help="original GCS identity of --files config")
    required = (
        "input",
        "input-manifest",
        "output",
        "config",
        "run-id",
        "attempt-id",
        "code-sha",
    )
    for name in (*required, "python-package"):
        parser.add_argument(f"--{name}")
    parser.add_argument("--storage", choices=("local", "gcs"), default="local")
    args = parser.parse_args(argv)
    if args.manifest:
        if any(
            getattr(args, name.replace("-", "_")) is not None
            for name in (*required, "python-package")
        ):
            parser.error(
                "--manifest validation cannot be combined with stage arguments"
            )
    elif any(getattr(args, name.replace("-", "_")) is None for name in required):
        parser.error("run mode requires " + ", ".join("--" + name for name in required))
    spark = None
    try:
        if args.manifest:
            if args.config_uri:
                raise ValueError("--config-uri belongs to run mode")
            check_manifest_access(args.manifest, args.storage)
            manifest = read_json(artifact_path(args.manifest).as_posix())
            check_manifest_access(manifest, args.storage)
            validate_ml_manifest(manifest)
            print("PASS: completed ML runner receipt, children and byte identities")
            return 0
        check_execution(args)
        if args.config_uri:
            # Verify the localized --files bytes before using the durable identity.
            local = file_reference(args.config)
            remote = file_reference(args.config_uri)
            if any(local[key] != remote[key] for key in ("sha256", "bytes")):
                raise ValueError("distributed ML config differs from its original URI")
            args.config = args.config_uri
        spark = create_stage_spark("runner-development-ml")
        spark.sparkContext.setLogLevel("WARN")
        result = run_stage(spark, args)
        print(f"PASS: ML runner stage; output={result['output_uri']}")
        return 0
    except Exception as exc:
        print(f"ML runner stage failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
