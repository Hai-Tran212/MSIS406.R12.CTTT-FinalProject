"""Run bounded CSV health checks; whole-file hashing is explicitly opt-in."""

import argparse
import calendar
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from itertools import islice
import math
from pathlib import Path
import re
import sys
import tempfile

import yaml


RAW_COLUMNS = [
    "event_time",
    "event_type",
    "product_id",
    "category_id",
    "category_code",
    "brand",
    "price",
    "user_id",
    "user_session",
]

DEFAULT_RULES = {
    "valid_event_types": ["view", "cart", "remove_from_cart", "purchase"],
    "minimum_price": 0,
    "source_session_max_length": 128,
    "max_issue_examples": 5,
}
TYPED_COLUMNS = ["event_time", "product_id", "category_id", "price", "user_id"]
RULE_NAMES = [
    "invalid_event_time",
    "outside_study_months",
    "invalid_event_type",
    "invalid_product_id",
    "invalid_category_id",
    "invalid_user_id",
    "invalid_price",
    "non_finite_price",
    "negative_price",
]


def price_statistics(prices):
    """Exact descriptive statistics for finite prices in the checked records."""
    if not prices:
        return {"count": 0, "min": None, "max": None, "mean": None, "percentiles": {}}
    ordered = sorted(prices)

    def percentile(fraction):
        position = (len(ordered) - 1) * fraction
        lower = math.floor(position)
        upper = math.ceil(position)
        weight = position - lower
        return (1 - weight) * ordered[lower] + weight * ordered[upper]

    percentiles = {
        name: percentile(fraction)
        for name, fraction in [
            ("p25", 0.25),
            ("p50", 0.5),
            ("p75", 0.75),
            ("p95", 0.95),
            ("p99", 0.99),
        ]
    }
    iqr = percentiles["p75"] - percentiles["p25"]
    lower = percentiles["p25"] - 1.5 * iqr
    upper = percentiles["p75"] + 1.5 * iqr
    return {
        "count": len(ordered),
        "min": ordered[0],
        "max": ordered[-1],
        "mean": math.fsum(value / len(ordered) for value in ordered),
        "percentiles": percentiles,
        "percentile_method": "linear_interpolation_at_(n-1)*p",
        "zero_count": ordered.count(0),
        "negative_count": sum(value < 0 for value in ordered),
        "outliers": {
            "method": "outside_p25_minus_1.5_IQR_or_p75_plus_1.5_IQR",
            "lower_bound": lower if math.isfinite(lower) else None,
            "upper_bound": upper if math.isfinite(upper) else None,
            "count": sum(value < lower or value > upper for value in ordered),
            "interpretation": "descriptive_only_not_a_rejection_rule",
        },
    }


def new_group():
    return {
        "records": 0,
        "invalid_records": 0,
        "duplicate_records": 0,
        "null_counts": Counter({name: 0 for name in RAW_COLUMNS}),
        "prices": [],
    }


def update_group(group, values, parsed, failures, duplicate):
    group["records"] += 1
    group["invalid_records"] += bool(failures)
    group["duplicate_records"] += duplicate
    for name, value in values.items():
        group["null_counts"][name] += value == ""
    if parsed["price"] is not None and math.isfinite(parsed["price"]):
        group["prices"].append(parsed["price"])


def finish_group(group):
    return {
        "records": group["records"],
        "invalid_records": group["invalid_records"],
        "duplicate_records": group["duplicate_records"],
        "null_counts": dict(group["null_counts"]),
        "null_rates": {
            name: count / group["records"]
            for name, count in group["null_counts"].items()
        },
        "price_statistics": price_statistics(group["prices"]),
    }


def coverage_summary(profiles, dataset, required_event_types):
    declared_months = set(dataset["months"])
    expected_dates = set()
    for month in declared_months:
        parsed = datetime.strptime(month, "%Y-%m")
        expected_dates.update(
            f"{month}-{day:02d}"
            for day in range(1, calendar.monthrange(parsed.year, parsed.month)[1] + 1)
        )
    observed_months = {
        month for profile in profiles for month in profile["event_time"]["month_counts"]
    }
    observed_types = {
        event.strip() for profile in profiles for event in profile["event_type_counts"]
    }
    observed_dates = {
        date
        for profile in profiles
        for date in profile["descriptive_statistics"]["by_date_utc"]
    }
    return {
        "declared_months": sorted(declared_months),
        "observed_months": sorted(observed_months),
        "missing_months": sorted(declared_months - observed_months),
        "required_event_types": required_event_types,
        "observed_event_types": sorted(observed_types),
        "missing_required_event_types": sorted(
            set(required_event_types) - observed_types
        ),
        "required_month_and_event_coverage_satisfied": declared_months
        <= observed_months
        and set(required_event_types) <= observed_types,
        "observed_dates_utc": sorted(observed_dates),
        "observed_study_days": len(observed_dates & expected_dates),
        "expected_calendar_days": len(expected_dates),
        "unobserved_dates_utc": sorted(expected_dates - observed_dates),
        "all_calendar_days_observed": expected_dates <= observed_dates,
        "representativeness": "not_established_by_bounded_prefix_samples",
        "purpose": "phase0_source_profiling_not_ML_or_full_ETL_input",
    }


def validate_report(report):
    """Check count/metric invariants before publishing a completed profile."""
    for profile in report["files"]:
        counts = profile["counts"]
        health = profile["health"]
        count = counts["records_profiled"]
        well_formed = counts["well_formed_records"]
        checks = [
            count == well_formed + counts["malformed_records"],
            count == sum(counts["field_count_distribution"].values()),
            count
            == health["valid_unique_records"]
            + health["valid_duplicate_records"]
            + health["invalid_records"],
            well_formed
            == sum(profile["event_type_counts"].values())
            + profile["null_counts"]["event_type"],
            all(
                sum(metric.values()) == well_formed
                for metric in profile["parseability"].values()
            ),
            all(0 <= value <= well_formed for value in profile["null_counts"].values()),
            well_formed
            == sum(
                group["records"]
                for group in profile["descriptive_statistics"]["by_event_type"]
            ),
            profile["parseability"]["event_time"]["parseable"]
            == sum(
                group["records"]
                for group in profile["descriptive_statistics"]["by_date_utc"].values()
            ),
            profile["descriptive_statistics"]["price"]["count"]
            == profile["parseability"]["price"]["parseable"]
            - health["rule_violation_counts"]["non_finite_price"],
            profile["header"] == RAW_COLUMNS,
            bool(re.fullmatch(r"[0-9a-f]{64}", profile["sample_content_sha256"])),
            profile["scope"]["total_source_records"]
            == (count if profile["scope"]["reached_eof"] else None),
        ]
        if not all(checks):
            raise ValueError(f"Profile validation failed for {profile['path']}")
    return {
        "status": "passed",
        "checks": [
            "reconciliation",
            "schema",
            "parseability",
            "groups",
            "price",
            "sample_digest",
        ],
    }


def check_row(values, rules, study_months):
    """Report all rule failures rather than stopping at the first bad field."""
    parsed = {}
    for name in TYPED_COLUMNS:
        value = values[name]
        parsed[name] = None
        if value == "":
            continue
        try:
            if name == "event_time":
                parsed[name] = datetime.strptime(
                    value, "%Y-%m-%d %H:%M:%S UTC"
                ).replace(tzinfo=timezone.utc)
            elif name == "price":
                if "_" in value:
                    raise ValueError("Invalid numeric syntax")
                parsed[name] = float(value)
            else:
                if not re.fullmatch(r"[+-]?[0-9]+", value.strip()):
                    raise ValueError("Invalid integer syntax")
                number = int(value)
                if not -(2**63) <= number < 2**63:
                    raise ValueError("Integer outside BIGINT range")
                parsed[name] = number
        except (ValueError, OverflowError):
            pass
    failures = []
    if parsed["event_time"] is None:
        failures.append("invalid_event_time")
    elif study_months and parsed["event_time"].strftime("%Y-%m") not in study_months:
        failures.append("outside_study_months")
    if values["event_type"].strip() not in rules["valid_event_types"]:
        failures.append("invalid_event_type")
    for name in ["product_id", "category_id", "user_id"]:
        if parsed[name] is None or parsed[name] <= 0:
            failures.append(f"invalid_{name}")
    price = parsed["price"]
    if price is None or not math.isfinite(price) or price < rules["minimum_price"]:
        failures.append("invalid_price")
    if price is not None and not math.isfinite(price):
        failures.append("non_finite_price")
    elif price is not None and price < rules["minimum_price"]:
        failures.append("negative_price")
    warnings = [
        f"missing_{name}"
        for name in ["category_code", "brand"]
        if not values[name].strip()
    ]
    session = values["user_session"]
    if (
        not session.strip()
        or len(session) > rules["source_session_max_length"]
        or any(ord(char) < 32 or ord(char) == 127 for char in session)
    ):
        warnings.append("invalid_source_user_session")
    return parsed, failures, warnings


def sha256_file(path: Path) -> str:
    """Hash every source byte, including the header, using the M1 reference."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def profile_file(
    path: Path,
    max_records: int | None = 10000,
    *,
    checksum: bool = False,
    rules: dict | None = None,
    study_months: list | None = None,
) -> dict:
    """Count logical records; a bounded prefix is explicitly labelled a sample."""
    if max_records is not None and max_records < 1:
        raise ValueError("max_records must be positive")
    before = path.stat()
    if not path.is_file() or before.st_size == 0:
        raise ValueError(f"Input must be a nonempty CSV file: {path}")
    rules = {**DEFAULT_RULES, **(rules or {})}
    digest = sha256_file(path) if checksum else None
    nulls = Counter({name: 0 for name in RAW_COLUMNS})
    blanks = Counter({name: 0 for name in RAW_COLUMNS})
    parseability = {
        name: {"missing": 0, "parseable": 0, "unparseable": 0} for name in TYPED_COLUMNS
    }
    violations = Counter({name: 0 for name in RULE_NAMES})
    warning_counts = Counter(
        {
            "missing_brand": 0,
            "missing_category_code": 0,
            "invalid_source_user_session": 0,
        }
    )
    issue_examples = []
    seen = {}
    seen_valid = set()
    duplicate_examples = []
    sample_digest = hashlib.sha256()
    prices = []
    distinct_values = {
        name: set()
        for name in ["user_id", "product_id", "category_id", "category_code", "brand"]
    }
    date_groups = {}
    event_groups = {}
    duplicate_records = valid_duplicates = invalid_records = warning_records = 0
    event_types = Counter()
    months = Counter()
    widths = Counter()
    malformed_examples = []
    count = valid_width = invalid_timestamps = null_timestamps = 0
    minimum = maximum = None
    reached_eof = False
    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter=",", quotechar='"', strict=True)
        header = next(reader, None)
        if header != RAW_COLUMNS:
            raise ValueError(f"Unexpected CSV header in {path}: {header!r}")
        for row in islice(reader, max_records):
            count += 1
            sample_digest.update(
                json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode(
                    "utf-8"
                )
                + b"\n"
            )
            widths[len(row)] += 1
            if len(row) != len(RAW_COLUMNS):
                invalid_records += 1
                if len(malformed_examples) < 5:
                    malformed_examples.append(
                        {"record_number": count, "field_count": len(row)}
                    )
                continue
            valid_width += 1
            for name, value in zip(RAW_COLUMNS, row):
                nulls[name] += value == ""
                blanks[name] += value != "" and not value.strip()
            values = dict(zip(RAW_COLUMNS, row))
            parsed, failures, warnings = check_row(values, rules, study_months)
            if parsed["price"] is not None and math.isfinite(parsed["price"]):
                prices.append(parsed["price"])
            for name in distinct_values:
                if name in ["user_id", "product_id", "category_id"]:
                    if parsed[name] is not None and parsed[name] > 0:
                        distinct_values[name].add(parsed[name])
                elif values[name].strip():
                    distinct_values[name].add(values[name])
            for name in TYPED_COLUMNS:
                state = (
                    "missing"
                    if values[name] == ""
                    else "unparseable" if parsed[name] is None else "parseable"
                )
                parseability[name][state] += 1
            violations.update(failures)
            warning_counts.update(warnings)
            invalid_records += bool(failures)
            warning_records += bool(warnings)
            if (failures or warnings) and len(issue_examples) < rules[
                "max_issue_examples"
            ]:
                issue_examples.append(
                    {"record_number": count, "failures": failures, "warnings": warnings}
                )
            snapshot = {
                name: value if value != "" else None for name, value in values.items()
            }
            fingerprint = hashlib.sha256(
                json.dumps(snapshot, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            duplicate = fingerprint in seen
            if duplicate:
                duplicate_records += 1
                if len(duplicate_examples) < rules["max_issue_examples"]:
                    duplicate_examples.append(
                        {
                            "record_number": count,
                            "first_record_number": seen[fingerprint],
                        }
                    )
            else:
                seen[fingerprint] = count
            if not failures:
                valid_duplicates += fingerprint in seen_valid
                seen_valid.add(fingerprint)
            event_type = values["event_type"] or None
            update_group(
                event_groups.setdefault(event_type, new_group()),
                values,
                parsed,
                failures,
                duplicate,
            )
            if parsed["event_time"] is not None:
                date = parsed["event_time"].date().isoformat()
                update_group(
                    date_groups.setdefault(date, new_group()),
                    values,
                    parsed,
                    failures,
                    duplicate,
                )
            if row[1] != "":
                event_types[row[1]] += 1
            if row[0] == "":
                null_timestamps += 1
                continue
            timestamp = parsed["event_time"]
            if timestamp is None:
                invalid_timestamps += 1
                continue
            months[timestamp.strftime("%Y-%m")] += 1
            minimum = timestamp if minimum is None else min(minimum, timestamp)
            maximum = timestamp if maximum is None else max(maximum, timestamp)
        # At the exact limit, conservatively label sample without reading ahead.
        reached_eof = max_records is None or count < max_records
        csv_bytes_read = source.buffer.tell()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (
        after.st_size,
        after.st_mtime_ns,
        after.st_ino,
    ):
        raise ValueError(f"Source changed while profiling: {path}")
    assert count == len(seen_valid) + valid_duplicates + invalid_records
    health_status = (
        "fail"
        if invalid_records or count == 0
        else "warn" if duplicate_records or warning_records else "pass"
    )
    return {
        "path": path.as_posix(),
        "byte_size": before.st_size,
        "sha256": digest,
        "checksum_scope": "full_file_bytes" if checksum else "not_computed",
        "sample_content_sha256": sample_digest.hexdigest(),
        "sample_checksum_scope": "canonical_csv_records_in_order_no_header",
        "header": header,
        "raw_schema": [
            {"name": name, "type": "string", "nullable": True} for name in RAW_COLUMNS
        ],
        "scope": {
            "kind": "full" if reached_eof else "sample",
            "selection": "all_records" if reached_eof else "first_logical_records",
            "max_records": max_records,
            "csv_bytes_read_including_buffering": csv_bytes_read,
            "reached_eof": reached_eof,
            "total_source_records": count if reached_eof else None,
        },
        "counts": {
            "records_profiled": count,
            "well_formed_records": valid_width,
            "malformed_records": count - valid_width,
            "field_count_distribution": dict(sorted(widths.items())),
        },
        "malformed_examples": malformed_examples,
        "field_metrics_scope": "well_formed_records_only",
        "null_counts": dict(nulls),
        "null_rates": {
            name: value / valid_width if valid_width else None
            for name, value in nulls.items()
        },
        "blank_counts": dict(blanks),
        "parseability": parseability,
        "descriptive_statistics": {
            "scope": "checked_records_only_no_population_estimates",
            "price_scope": "finite_prices_including_otherwise_invalid_rows",
            "price": price_statistics(prices),
            "distinct_counts": {
                name: len(values) for name, values in distinct_values.items()
            },
            "distinct_policy": "positive_BIGINT_ids_nonblank_raw_categories_brands",
            "by_date_utc": {
                date: finish_group(group) for date, group in sorted(date_groups.items())
            },
            "by_event_type": [
                {"event_type": event_type, **finish_group(group)}
                for event_type, group in sorted(
                    event_groups.items(),
                    key=lambda item: (item[0] is not None, item[0] or ""),
                )
            ],
        },
        "health": {
            "status": health_status,
            "no_records": count == 0,
            "invalid_records": invalid_records,
            "valid_records_before_dedup": count - invalid_records,
            "valid_unique_records": len(seen_valid),
            "duplicate_records": duplicate_records,
            "valid_duplicate_records": valid_duplicates,
            "duplicate_scope": "within_this_file_checked_records",
            "duplicate_policy": "fixed_order_raw_fields_with_explicit_nulls",
            "duplicate_examples": duplicate_examples,
            "warning_records": warning_records,
            "rule_violation_counts": dict(violations),
            "warning_counts": dict(warning_counts),
            "issue_examples": issue_examples,
            "reconciliation_passed": True,
        },
        "event_type_counts": dict(sorted(event_types.items())),
        "event_time": {
            "timezone": "UTC",
            "format": "%Y-%m-%d %H:%M:%S UTC",
            "min": minimum.isoformat() if minimum else None,
            "max": maximum.isoformat() if maximum else None,
            "null_count": null_timestamps,
            "invalid_count": invalid_timestamps,
            "month_counts": dict(sorted(months.items())),
        },
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", nargs="+", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument(
        "--max-records",
        type=int,
        default=10000,
        help="Prefix per file (default: 10000)",
    )
    scope.add_argument(
        "--full", action="store_true", help="Explicitly scan all records"
    )
    parser.add_argument(
        "--checksum", action="store_true", help="Opt in to hashing all source bytes"
    )
    parser.add_argument(
        "--fail-on-issues",
        action="store_true",
        help="Exit 2 on health rule failures after writing the report",
    )
    args = parser.parse_args(argv)
    temporary = None
    try:
        if args.output.resolve() in {
            path.resolve() for path in [*args.input, args.config]
        }:
            raise ValueError("Output must differ from inputs and config")
        config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
        if len({path.resolve() for path in args.input}) != len(args.input):
            raise ValueError("Input paths must be distinct")
        profiles = []
        for path in args.input:
            limit = "full" if args.full else args.max_records
            print(
                f"Checking {path} (limit={limit}, checksum={args.checksum})...",
                file=sys.stderr,
            )
            profiles.append(
                profile_file(
                    path,
                    None if args.full else args.max_records,
                    checksum=args.checksum,
                    rules=config.get("health_check"),
                    study_months=config["dataset"]["months"],
                )
            )
        health_status = (
            "fail"
            if any(item["health"]["status"] == "fail" for item in profiles)
            else (
                "warn"
                if any(item["health"]["status"] == "warn" for item in profiles)
                else "pass"
            )
        )
        result = {
            "profile_version": 3,
            "status": "validating",
            "stage": "source_profile",
            "health_status": health_status,
            "health_rules": {**DEFAULT_RULES, **config.get("health_check", {})},
            "run_id": args.run_id,
            "attempt_id": args.attempt_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source": config["dataset"],
            "config_sha256": sha256_file(args.config),
            "parser": {
                "encoding": "utf-8-sig",
                "delimiter": ",",
                "quotechar": '"',
                "doublequote": True,
                "escapechar": None,
                "multiline": True,
                "strict": True,
                "null_policy": "empty_field_only",
            },
            "files": profiles,
            "coverage": coverage_summary(
                profiles,
                config["dataset"],
                config.get("profiling", {}).get(
                    "required_event_types", ["view", "cart", "purchase"]
                ),
            ),
        }
        result["validation"] = validate_report(result)
        result["status"] = "completed"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=args.output.parent, delete=False
        ) as target:
            temporary = Path(target.name)
            json.dump(result, target, ensure_ascii=False, indent=2, allow_nan=False)
            target.write("\n")
        temporary.replace(args.output)
        print(f"Wrote {args.output}; health={health_status}")
        return 2 if args.fail_on_issues and health_status == "fail" else 0
    except (OSError, ValueError, csv.Error, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"Profile failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
