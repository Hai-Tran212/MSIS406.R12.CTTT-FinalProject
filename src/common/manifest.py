"""Validate the local M1 fixture/Silver handoff; cloud I/O belongs to Phase 2."""

import argparse
import json
import math
from pathlib import Path
import re
import sys

from ingestion.profile_input import sha256_file


ETL_COUNTS = (
    "etl_input_events",
    "silver_events",
    "duplicates_removed",
    "quarantine_events",
)


def validate_manifest(manifest):
    """Check metadata and reconciliation, without trusting status alone."""
    if not isinstance(manifest, dict) or manifest.get("status") != "completed":
        raise ValueError("manifest.status must be completed")
    if manifest.get("stage") not in {"fixture_contract", "bronze_to_silver"}:
        raise ValueError("unsupported M1 stage")
    for name in ("run_id", "attempt_id"):
        if not isinstance(manifest.get(name), str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.-]*", manifest[name]
        ):
            raise ValueError(f"invalid {name}")
    if not isinstance(manifest.get("code_sha"), str) or not re.fullmatch(
        r"[0-9a-f]{40}|[0-9a-f]{64}", manifest["code_sha"]
    ):
        raise ValueError("code_sha must be a full Git commit SHA")
    if (
        not isinstance(manifest.get("contract_version"), str)
        or not manifest["contract_version"].strip()
    ):
        raise ValueError("contract_version is required")
    duration = manifest.get("duration_seconds")
    if (
        type(duration) not in (int, float)
        or not math.isfinite(duration)
        or duration < 0
    ):
        raise ValueError("duration_seconds must be finite and nonnegative")
    if not isinstance(manifest.get("output_uri"), str) or not manifest["output_uri"]:
        raise ValueError("output_uri is required")

    references = []
    for name in ("input_manifests", "input_sources", "output_checksums"):
        entries = manifest.get(name)
        if not isinstance(entries, list):
            raise ValueError(f"{name} must be a list")
        references.extend(entries)
    if not manifest["input_manifests"] and not manifest["input_sources"]:
        raise ValueError("at least one input manifest or source is required")
    if not manifest["output_checksums"]:
        raise ValueError("output_checksums must not be empty")
    references.append(manifest.get("config"))
    if "python_package" not in manifest:
        raise ValueError("python_package is required (null for local fixture)")
    if manifest["python_package"] is not None:
        references.append(manifest["python_package"])
    for reference in references:
        if not isinstance(reference, dict):
            raise ValueError("checksum reference must be an object")
        if not isinstance(reference.get("uri"), str) or not reference["uri"]:
            raise ValueError("checksum reference needs a URI")
        if not isinstance(reference.get("sha256"), str) or not re.fullmatch(
            r"[0-9a-f]{64}", reference["sha256"]
        ):
            raise ValueError("checksum reference needs a full SHA-256")
    for reference in manifest["output_checksums"]:
        if type(reference.get("bytes")) is not int or reference["bytes"] < 0:
            raise ValueError("output checksum needs nonnegative bytes")

    counts = manifest.get("counts")
    if not isinstance(counts, dict):
        raise ValueError("counts must be an object")
    for name in ETL_COUNTS:
        if type(counts.get(name)) is not int or counts[name] < 0:
            raise ValueError(f"counts.{name} must be a nonnegative integer")
    if counts[ETL_COUNTS[0]] != sum(counts[name] for name in ETL_COUNTS[1:]):
        raise ValueError(
            "ETL reconciliation failed: raw != silver + duplicates + quarantine"
        )


def validate_local_files(manifest):
    """Resolve local paths relative to the repo working directory and hash bytes."""
    validate_manifest(manifest)
    references = (
        manifest["input_manifests"]
        + manifest["input_sources"]
        + [manifest["config"]]
        + manifest["output_checksums"]
    )
    if manifest["python_package"] is not None:
        references.append(manifest["python_package"])
    for reference in references:
        uri = reference["uri"]
        if "://" in uri:
            raise ValueError("local validator requires local paths, not cloud URIs")
        path = Path(uri)
        if sha256_file(path) != reference["sha256"]:
            raise ValueError(f"checksum mismatch: {uri}")
        if "bytes" in reference and path.stat().st_size != reference["bytes"]:
            raise ValueError(f"byte size mismatch: {uri}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        validate_local_files(manifest)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Manifest validation failed: {exc}", file=sys.stderr)
        return 1
    print("PASS: M1 manifest metadata, reconciliation and local checksums")
    return 0


if __name__ == "__main__":
    sys.exit(main())
