"""Verify profile scope, CSV boundaries and failure behavior on tiny inputs."""

import csv
import hashlib
import json
from pathlib import Path

import pytest

from ingestion.profile_input import (
    RAW_COLUMNS,
    coverage_summary,
    main,
    price_statistics,
    profile_file,
    validate_report,
)


FIXTURE = Path("tests/fixtures/bronze_fixture.csv")


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(RAW_COLUMNS)
        writer.writerows(rows)
    return path


def test_fixture_profile():
    result = profile_file(FIXTURE)
    assert result["scope"]["kind"] == "full"
    assert result["scope"]["total_source_records"] == 20
    assert result["counts"]["well_formed_records"] == 18
    assert result["counts"]["malformed_records"] == 2
    assert result["event_type_counts"] == {
        "view": 14,
        "cart": 1,
        "purchase": 1,
        "unknown": 1,
    }
    assert result["null_counts"]["event_type"] == 1
    assert result["null_counts"]["event_time"] == 1
    assert result["null_counts"]["price"] == 1
    assert result["event_time"]["invalid_count"] == 1
    assert result["event_time"]["min"] == "2019-10-01T00:00:00+00:00"
    assert result["event_time"]["max"] == "2019-11-01T00:10:00+00:00"
    assert result["event_time"]["month_counts"] == {"2019-10": 5, "2019-11": 11}
    assert result["byte_size"] == FIXTURE.stat().st_size
    assert result["sha256"] is None
    assert result["checksum_scope"] == "not_computed"
    assert result["health"]["invalid_records"] == 14
    assert result["health"]["duplicate_records"] == 1
    assert result["health"]["valid_duplicate_records"] == 1
    assert result["health"]["duplicate_examples"] == [
        {"record_number": 6, "first_record_number": 1}
    ]
    assert result["health"]["valid_unique_records"] == 5
    assert result["health"]["rule_violation_counts"]["invalid_price"] == 5
    assert result["health"]["status"] == "fail"


def test_sample_scope_does_not_claim_source_count_or_date_range():
    sample = profile_file(FIXTURE, 2)
    assert sample["scope"]["kind"] == "sample"
    assert sample["scope"]["total_source_records"] is None
    assert sample["counts"]["records_profiled"] == 2
    assert sample["event_time"]["month_counts"] == {"2019-10": 2}
    assert sample["sha256"] is None
    assert profile_file(FIXTURE, 20)["scope"]["kind"] == "sample"
    assert profile_file(FIXTURE, 21)["scope"]["kind"] == "full"


def test_checksum_is_opt_in_and_not_called_for_default_sample(monkeypatch):
    def forbidden_hash(path):
        raise AssertionError("Default health check must not scan the full source")

    from ingestion import profile_input

    expected = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    assert profile_file(FIXTURE, 2, checksum=True)["sha256"] == expected
    monkeypatch.setattr(profile_input, "sha256_file", forbidden_hash)
    assert profile_file(FIXTURE, 2)["checksum_scope"] == "not_computed"


def test_sample_does_not_parse_past_limit(tmp_path):
    path = tmp_path / "trailing-error.csv"
    prefix = FIXTURE.read_text(encoding="utf-8").splitlines()[:2]
    path.write_text("\n".join(prefix) + '\n"broken quote', encoding="utf-8")
    assert profile_file(path, 1)["counts"]["records_profiled"] == 1
    with pytest.raises(csv.Error):
        profile_file(path, None)


def test_price_distribution_and_outliers():
    result = price_statistics([0, 10, 20, 30, 1000])
    assert result["count"] == 5
    assert result["min"] == 0
    assert result["max"] == 1000
    assert result["mean"] == 212
    assert result["percentiles"] == pytest.approx(
        {"p25": 10, "p50": 20, "p75": 30, "p95": 806, "p99": 961.2}
    )
    assert result["outliers"]["lower_bound"] == -20
    assert result["outliers"]["upper_bound"] == 60
    assert result["outliers"]["count"] == 1
    assert price_statistics([])["count"] == 0
    assert price_statistics([1e308, 1e308])["mean"] == 1e308


def test_sample_descriptive_groups_and_distinct_values():
    result = profile_file(FIXTURE)
    stats = result["descriptive_statistics"]
    assert stats["price"]["count"] == 14
    assert stats["price"]["min"] == -1
    assert stats["price"]["negative_count"] == 1
    assert stats["distinct_counts"] == {
        "user_id": 2,
        "product_id": 4,
        "category_id": 2,
        "category_code": 3,
        "brand": 2,
    }
    assert stats["by_date_utc"]["2019-10-01"]["records"] == 5
    assert stats["by_date_utc"]["2019-10-01"]["duplicate_records"] == 1
    by_type = {group["event_type"]: group for group in stats["by_event_type"]}
    assert by_type[None]["records"] == 1
    assert by_type[None]["invalid_records"] == 1
    assert by_type["view"]["records"] == 14
    assert by_type["view"]["null_counts"]["price"] == 1
    validate_report({"files": [result]})


def test_coverage_reports_unobserved_dates_without_population_claims():
    result = profile_file(FIXTURE)
    coverage = coverage_summary(
        [result], {"months": ["2019-10", "2019-11"]}, ["view", "cart", "purchase"]
    )
    assert coverage["observed_study_days"] == 2
    assert coverage["expected_calendar_days"] == 61
    assert coverage["required_month_and_event_coverage_satisfied"]
    assert not coverage["all_calendar_days_observed"]
    assert len(coverage["unobserved_dates_utc"]) == 59
    prefix = profile_file(FIXTURE, 1)
    missing = coverage_summary(
        [prefix], {"months": ["2019-10", "2019-11"]}, ["view", "cart", "purchase"]
    )
    assert missing["missing_months"] == ["2019-11"]
    assert missing["missing_required_event_types"] == ["cart", "purchase"]
    assert not missing["required_month_and_event_coverage_satisfied"]


def test_sample_digest_is_reproducible_and_changes_with_content(tmp_path):
    original = profile_file(FIXTURE, 2)
    assert (
        original["sample_content_sha256"]
        == profile_file(FIXTURE, 2)["sample_content_sha256"]
    )
    changed = tmp_path / "changed.csv"
    changed.write_text(
        FIXTURE.read_text(encoding="utf-8").replace("10.00", "11.00"), encoding="utf-8"
    )
    assert (
        original["sample_content_sha256"]
        != profile_file(changed, 2)["sample_content_sha256"]
    )


def test_failed_profile_validation_prevents_publication(tmp_path, monkeypatch):
    from ingestion import profile_input

    bad = profile_file(FIXTURE)
    bad["counts"]["records_profiled"] += 1
    monkeypatch.setattr(profile_input, "profile_file", lambda *args, **kwargs: bad)
    output = tmp_path / "invalid-profile.json"
    assert (
        main(
            [
                "--input",
                str(FIXTURE),
                "--output",
                str(output),
                "--config",
                "configs/project.yaml",
                "--run-id",
                "test",
                "--attempt-id",
                "01",
            ]
        )
        == 1
    )
    assert not output.exists()


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("product_id", "0", "invalid_product_id"),
        ("product_id", "1.5", "invalid_product_id"),
        ("product_id", str(2**63), "invalid_product_id"),
        ("category_id", "-1", "invalid_category_id"),
        ("user_id", "", "invalid_user_id"),
        ("event_type", "", "invalid_event_type"),
        ("event_type", "unknown", "invalid_event_type"),
        ("event_time", "2019-02-30 00:00:00 UTC", "invalid_event_time"),
        ("event_time", "2020-01-01 00:00:00 UTC", "outside_study_months"),
        ("price", "", "invalid_price"),
        ("price", "bad", "invalid_price"),
        ("price", "1_0", "invalid_price"),
        ("price", "NaN", "non_finite_price"),
        ("price", "Infinity", "non_finite_price"),
        ("price", "-Infinity", "non_finite_price"),
        ("price", "1e309", "non_finite_price"),
        ("price", "-0.01", "negative_price"),
    ],
)
def test_health_rules(tmp_path, field, value, reason):
    row = ["2019-10-01 00:00:00 UTC", "view", "1", "2", "cat", "brand", "0", "3", "s"]
    row[RAW_COLUMNS.index(field)] = value
    path = write_csv(tmp_path / "rules.csv", [row])
    result = profile_file(path, study_months=["2019-10", "2019-11"])
    assert result["health"]["rule_violation_counts"][reason] == 1
    assert result["health"]["invalid_records"] == 1
    assert result["health"]["status"] == "fail"


def test_parseability_is_separate_from_business_validity(tmp_path):
    rows = [
        ["2019-10-01 00:00:00 UTC", "view", "1", "2", "cat", "brand", price, "3", "s"]
        for price in ["", "bad", "NaN", "-1", "0"]
    ]
    result = profile_file(write_csv(tmp_path / "parse.csv", rows))
    assert result["parseability"]["price"] == {
        "missing": 1,
        "parseable": 3,
        "unparseable": 1,
    }
    assert result["health"]["invalid_records"] == 4


@pytest.mark.parametrize("with_data,expected", [(False, "fail"), (True, "pass")])
def test_no_records_and_clean_zero_price(tmp_path, with_data, expected):
    row = ["2019-10-01 00:00:00 UTC", "view", "1", "2", "cat", "brand", "0", "3", "s"]
    path = write_csv(tmp_path / "clean.csv", [row] if with_data else [])
    result = profile_file(path)
    assert result["health"]["status"] == expected
    assert result["health"]["no_records"] is not with_data


def test_invalid_duplicates_and_fingerprint_boundaries(tmp_path):
    row = ["2019-10-01 00:00:00 UTC", "view", "1", "2", "", "a||b", "0", "3", "s"]
    literal = row.copy()
    literal[4] = "<NULL>"
    boundary = row.copy()
    boundary[4:6] = ["a", "|b"]
    bad = row.copy()
    bad[6] = "NaN"
    result = profile_file(
        write_csv(tmp_path / "duplicates.csv", [row, row, literal, boundary, bad, bad])
    )
    health = result["health"]
    assert health["duplicate_records"] == 2
    assert health["valid_duplicate_records"] == 1
    assert health["valid_unique_records"] == 3
    assert health["invalid_records"] == 2
    assert health["reconciliation_passed"]


@pytest.mark.parametrize("session", ["", "  ", "x" * 129, "bad\x01session"])
def test_optional_missing_fields_and_session_are_warnings(tmp_path, session):
    row = [
        "2019-10-01 00:00:00 UTC",
        "remove_from_cart",
        "1",
        "2",
        "",
        "  ",
        "0",
        "3",
        session,
    ]
    result = profile_file(write_csv(tmp_path / "warnings.csv", [row]))
    assert result["health"]["status"] == "warn"
    assert result["health"]["invalid_records"] == 0
    assert result["health"]["warning_counts"]["invalid_source_user_session"] == 1
    assert result["null_counts"]["category_code"] == 1
    assert result["blank_counts"]["brand"] == 1


def test_fail_on_issues_writes_report_and_returns_nonzero(tmp_path):
    output = tmp_path / "health.json"
    args = [
        "--input",
        str(FIXTURE),
        "--output",
        str(output),
        "--config",
        "configs/project.yaml",
        "--run-id",
        "health",
        "--attempt-id",
        "01",
        "--fail-on-issues",
    ]
    assert main(args) == 2
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["status"] == "completed"
    assert report["health_status"] == "fail"
    assert report["files"][0]["sha256"] is None


def test_logical_csv_record_and_utc_range(tmp_path):
    path = write_csv(
        tmp_path / "multiline.csv",
        [
            [
                "2019-11-01 00:00:00 UTC",
                "view",
                "1",
                "2",
                "a,b",
                'a "quoted"\nbrand',
                "1.0",
                "3",
                "<NULL>",
            ],
            ["2019-10-31 23:59:59 UTC", "cart", "1", "2", "", "", "0", "3", ""],
        ],
    )
    result = profile_file(path)
    assert result["counts"]["records_profiled"] == 2
    assert result["counts"]["malformed_records"] == 0
    assert result["null_counts"]["user_session"] == 1
    assert result["event_time"]["min"] == "2019-10-31T23:59:59+00:00"
    assert result["event_time"]["max"] == "2019-11-01T00:00:00+00:00"


def test_bad_header_and_invalid_limits(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("wrong,header\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="header"):
        profile_file(path)
    with pytest.raises(ValueError, match="positive"):
        profile_file(FIXTURE, 0)


def test_cli_publishes_scoped_json_and_preserves_sources(tmp_path):
    output = tmp_path / "profile.json"
    original = FIXTURE.read_bytes()
    assert (
        main(
            [
                "--input",
                str(FIXTURE),
                "--output",
                str(output),
                "--config",
                "configs/project.yaml",
                "--run-id",
                "test",
                "--attempt-id",
                "01",
                "--max-records",
                "2",
            ]
        )
        == 0
    )
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["status"] == "completed"
    assert result["files"][0]["scope"]["kind"] == "sample"
    assert result["run_id"] == "test"
    assert FIXTURE.read_bytes() == original


@pytest.mark.parametrize("case", ["missing", "empty", "bad_header", "broken_quote"])
def test_failed_cli_does_not_publish_profile(tmp_path, case):
    path = tmp_path / "input.csv"
    if case == "empty":
        path.touch()
    elif case == "bad_header":
        path.write_text("wrong\n", encoding="utf-8")
    elif case == "broken_quote":
        path.write_text(",".join(RAW_COLUMNS) + '\n"unclosed quote', encoding="utf-8")
    output = tmp_path / "profile.json"
    assert (
        main(
            [
                "--input",
                str(path),
                "--output",
                str(output),
                "--config",
                "configs/project.yaml",
                "--run-id",
                "test",
                "--attempt-id",
                "01",
            ]
        )
        == 1
    )
    assert not output.exists()


def test_cli_rejects_source_overwrite(tmp_path):
    path = write_csv(tmp_path / "source.csv", [])
    original = path.read_bytes()
    assert (
        main(
            [
                "--input",
                str(path),
                "--output",
                str(path),
                "--config",
                "configs/project.yaml",
                "--run-id",
                "test",
                "--attempt-id",
                "01",
            ]
        )
        == 1
    )
    assert path.read_bytes() == original
