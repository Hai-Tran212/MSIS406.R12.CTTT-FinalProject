"""Small Python oracle for the Phase 1 contract, not a production Silver stage."""

import argparse
import csv
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time

import yaml

from common.manifest import validate_local_files
from ingestion.profile_input import RAW_COLUMNS, check_row, sha256_file


def load_contract(path):
    contract = yaml.safe_load(path.read_text(encoding="utf-8"))
    shared = yaml.safe_load(Path(contract["shared_config"]).read_text(encoding="utf-8"))
    if contract["timezone"] != shared["project"]["timezone"]:
        raise ValueError("contract timezone must match shared config")
    contract["study_months"] = shared["dataset"]["months"]
    return contract


def fixture_result(paths, contract):
    """Evaluate at most 200 synthetic records; Spark will implement Phase 2."""
    if [field["name"] for field in contract["raw"]["fields"]] != RAW_COLUMNS:
        raise ValueError("contract must declare the exact nine raw fields in order")
    csv_config = contract["raw"]["csv"]
    valid = {}
    quarantine = []
    raw_count = duplicates = 0
    for path in paths:
        with path.open("r", encoding=csv_config["encoding"], newline="") as source:
            reader = csv.reader(
                source,
                **{
                    key: csv_config[key]
                    for key in (
                        "delimiter",
                        "quotechar",
                        "doublequote",
                        "escapechar",
                        "strict",
                    )
                },
            )
            if next(reader, None) != RAW_COLUMNS:
                raise ValueError(f"Unexpected CSV header: {path}")
            for number, row in enumerate(reader, 1):
                raw_count += 1
                if raw_count > 200:
                    raise ValueError(
                        "fixture oracle is limited to 200 synthetic records"
                    )
                tokens = [value if value != "" else None for value in row]
                snapshot = dict(zip(RAW_COLUMNS, (tokens + [None] * 9)[:9]))
                snapshot_json = json.dumps(
                    snapshot, ensure_ascii=False, separators=(",", ":")
                )
                values = {name: value or "" for name, value in snapshot.items()}
                parsed, failures, warnings = check_row(
                    values, contract["validation"], contract["study_months"]
                )
                structural_error = None
                if len(row) != len(RAW_COLUMNS):
                    failures.insert(0, "malformed_csv")
                    structural_error = f"expected 9 fields, got {len(row)}"
                reason = next(
                    (
                        name
                        for name in contract["validation"]["error_precedence"]
                        if name in failures
                    ),
                    None,
                )
                if reason:
                    parsed_values = {
                        name: (
                            value.isoformat() if isinstance(value, datetime) else value
                        )
                        for name, value in parsed.items()
                    }
                    price = parsed_values["price"]
                    if price is not None and not math.isfinite(price):
                        parsed_values["price"] = values["price"]
                    quarantine.append(
                        {
                            "source_file": path.name,
                            "record_number": number,
                            "error_reason": reason,
                            "structural_error": structural_error,
                            "_corrupt_record": None,
                            "parsed_field_snapshot": snapshot_json,
                            "raw_fields": tokens,
                            "parsed_values": parsed_values,
                        }
                    )
                    continue
                fingerprint = hashlib.sha256(snapshot_json.encode("utf-8")).hexdigest()
                if fingerprint in valid:
                    duplicates += 1
                    continue
                valid[fingerprint] = {
                    "event_time": parsed["event_time"].isoformat(),
                    "event_type": values["event_type"].strip(),
                    "product_id": parsed["product_id"],
                    "category_id": parsed["category_id"],
                    "category_code": (
                        values["category_code"]
                        if values["category_code"].strip()
                        else "unknown"
                    ),
                    "brand": values["brand"] if values["brand"].strip() else "unknown",
                    "price": parsed["price"],
                    "user_id": parsed["user_id"],
                    "source_user_session": snapshot["user_session"],
                    "source_user_session_valid": "invalid_source_user_session"
                    not in warnings,
                    "event_fingerprint": fingerprint,
                }

    silver = sorted(
        valid.values(),
        key=lambda row: (row["user_id"], row["event_time"], row["event_fingerprint"]),
    )
    previous_user = previous_time = None
    session_number = 0
    for row in silver:
        timestamp = datetime.fromisoformat(row["event_time"])
        if row["user_id"] != previous_user:
            session_number = 1
        elif (timestamp - previous_time).total_seconds() > contract["session"][
            "new_session_gap_seconds"
        ]:
            session_number += 1
        row["user_session"] = f"{row['user_id']}-{session_number:08d}"
        row["event_date"] = timestamp.date().isoformat()
        previous_user, previous_time = row["user_id"], timestamp
    return {
        "contract_version": contract["contract_version"],
        "counts": {
            "etl_input_events": raw_count,
            "silver_events": len(silver),
            "duplicates_removed": duplicates,
            "quarantine_events": len(quarantine),
        },
        "silver": silver,
        "quarantine": sorted(
            quarantine, key=lambda row: (row["source_file"], row["record_number"])
        ),
    }


def validate_result(actual, expected, contract):
    """Compare full values, not only counts; physical Parquet order is unspecified."""
    for section in ("silver", "quarantine"):
        fields = {field["name"] for field in contract[section]["fields"]}
        for row in actual[section]:
            if set(row) != fields:
                raise ValueError(f"{section} schema mismatch")
            for field in contract[section]["fields"]:
                if not field["nullable"] and row[field["name"]] is None:
                    raise ValueError(f"{section}.{field['name']} must not be null")
    actual = dict(actual)
    expected = dict(expected)
    for result in (actual, expected):
        result["silver"] = sorted(
            result["silver"], key=lambda row: row["event_fingerprint"]
        )
        result["quarantine"] = sorted(
            result["quarantine"],
            key=lambda row: (row["source_file"], row["record_number"]),
        )
    for name in ("contract_version", "counts", "silver", "quarantine"):
        if json.dumps(actual[name], sort_keys=True, allow_nan=False) != json.dumps(
            expected[name], sort_keys=True, allow_nan=False
        ):
            raise ValueError(f"fixture {name} differs from expected results")


def file_reference(path):
    return {
        "uri": path.as_posix(),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", nargs="+", required=True, type=Path)
    parser.add_argument(
        "--output", required=True, type=Path, help="output root; attempts are immutable"
    )
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument(
        "--code-sha",
        required=True,
        help="full Git SHA; uncommitted changes are not covered",
    )
    parser.add_argument(
        "--expected", type=Path, default=Path("tests/fixtures/bronze_expected.json")
    )
    args = parser.parse_args(argv)
    started = time.monotonic()
    try:
        for value in (args.run_id, args.attempt_id):
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value):
                raise ValueError("invalid run/attempt ID")
        contract = load_contract(args.config)
        expected = json.loads(args.expected.read_text(encoding="utf-8"))
        result = fixture_result(args.input, contract)
        validate_result(result, expected, contract)
        output = (
            args.output
            / f"run_id={args.run_id}"
            / "stage=fixture_contract"
            / f"attempt_id={args.attempt_id}"
        )
        if any(
            path.resolve().is_relative_to(output.resolve())
            for path in args.input + [args.config, args.expected]
        ):
            raise ValueError(
                "output attempt must not contain an input/config/expected file"
            )
        output.mkdir(parents=True, exist_ok=False)
        result_path = output / "fixture_result.json"
        result_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        validate_result(
            json.loads(result_path.read_text(encoding="utf-8")), expected, contract
        )
        manifest = {
            "status": "completed",
            "stage": "fixture_contract",
            "run_id": args.run_id,
            "attempt_id": args.attempt_id,
            "code_sha": args.code_sha,
            "contract_version": contract["contract_version"],
            "input_manifests": [],
            "input_sources": [
                file_reference(path)
                for path in args.input
                + [args.expected, Path(contract["shared_config"])]
            ],
            "config": file_reference(args.config),
            "python_package": None,
            "output_uri": output.as_posix(),
            "output_checksums": [file_reference(result_path)],
            "counts": result["counts"],
            "duration_seconds": time.monotonic() - started,
        }
        validate_local_files(manifest)
        with (output / "manifest.json").open("x", encoding="utf-8") as target:
            target.write(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
    except (OSError, ValueError, TypeError, KeyError, csv.Error, yaml.YAMLError) as exc:
        print(f"Fixture validation failed: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: {result['counts']}; manifest={output / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
