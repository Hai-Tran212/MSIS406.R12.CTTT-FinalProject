"""Tiny commands for runner tests; these are not analytics/ML implementations."""

import argparse
import os
from pathlib import Path
import sys
import time

import yaml

from common.manifest import validate_artifacts, validate_stage_metadata
from common.storage import (
    attempt_path,
    file_reference,
    read_json,
    reserve_attempt,
    write_json,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--manifest")
    parser.add_argument(
        "--stage", choices=["bronze_to_silver", "analytics", "ml", "serving"]
    )
    parser.add_argument("--input", nargs="+")
    parser.add_argument("--input-manifest")
    parser.add_argument("--output")
    parser.add_argument("--config")
    parser.add_argument("--run-id")
    parser.add_argument("--attempt-id")
    parser.add_argument("--code-sha")
    parser.add_argument("--python-package")
    parser.add_argument("--fail", action="store_true")
    parser.add_argument("--invalid-manifest", action="store_true")
    parser.add_argument("--sleep-seconds", type=float, default=0)
    args = parser.parse_args(argv)
    if args.validate:
        if args.fail:
            return 9
        manifest = read_json(args.manifest)
        validate_stage_metadata(manifest)
        validate_artifacts(manifest)
        payload = read_json(manifest["output_checksums"][0]["uri"])
        if payload != {
            "scope": "synthetic_command_fixture_only",
            "stage": manifest["stage"],
        }:
            raise ValueError("fixture output differs from expected")
        return 0
    output = attempt_path(args.output, args.run_id, args.stage, args.attempt_id)
    reserve_attempt(output)
    if args.sleep_seconds:
        write_json(output + "/sleeping.json", {"pid": os.getpid()})
    time.sleep(args.sleep_seconds)
    if args.fail:
        print("deliberate fixture failure", file=sys.stderr)
        return 7
    settings = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    result = output + "/result.json"
    write_json(result, {"scope": "synthetic_command_fixture_only", "stage": args.stage})
    upstream = read_json(args.input_manifest)
    if upstream.get("status") != "completed":
        raise ValueError("upstream manifest is not completed")
    manifest = {
        "status": "completed",
        "stage": args.stage,
        "run_id": args.run_id,
        "attempt_id": args.attempt_id,
        "code_sha": args.code_sha,
        "contract_version": "1.0.0",
        "config": file_reference(args.config),
        "input_manifests": [file_reference(args.input_manifest)],
        "input_sources": [file_reference(settings["shared_config"])],
        "python_package": (
            file_reference(args.python_package) if args.python_package else None
        ),
        "output_uri": output,
        "output_checksums": [file_reference(result)],
        "counts": {"fixture_records": 1},
        "duration_seconds": 0,
        "scope": "synthetic_command_fixture_only",
    }
    if args.stage == "bronze_to_silver":
        manifest["counts"] = {
            "etl_input_events": 1,
            "silver_events": 1,
            "duplicates_removed": 0,
            "quarantine_events": 0,
        }
    if args.invalid_manifest:
        manifest["status"] = "failed"
    write_json(output + "/manifest.json", manifest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
