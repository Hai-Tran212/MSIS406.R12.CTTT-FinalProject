"""Pin business expectations independently of the fixture oracle implementation."""

from collections import Counter
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import random

import pytest

from common.manifest import main as manifest_main, validate_manifest
from validate_fixture import fixture_result, load_contract, main, validate_result


INPUTS = [
    Path("tests/fixtures/bronze_fixture.csv"),
    Path("tests/fixtures/bronze_contract_cases.csv"),
]
CONFIG = Path("configs/data_contract.yaml")
EXPECTED = Path("tests/fixtures/bronze_expected.json")


@pytest.fixture
def contract():
    return load_contract(CONFIG)


def test_expected_counts_and_error_precedence(contract):
    result = fixture_result(INPUTS, contract)
    validate_result(result, json.loads(EXPECTED.read_text(encoding="utf-8")), contract)
    assert result["counts"] == {
        "etl_input_events": 40,
        "silver_events": 18,
        "duplicates_removed": 2,
        "quarantine_events": 20,
    }
    assert Counter(row["error_reason"] for row in result["quarantine"]) == {
        "malformed_csv": 2,
        "invalid_event_time": 4,
        "outside_study_months": 1,
        "invalid_event_type": 2,
        "invalid_product_id": 3,
        "invalid_category_id": 1,
        "invalid_user_id": 2,
        "invalid_price": 5,
    }
    # Invalid duplicate from the second file remains quarantined, not deduplicated.
    invalid_times = [
        row
        for row in result["quarantine"]
        if row["error_reason"] == "invalid_event_time"
    ]
    assert len(invalid_times) == 4
    malformed = [
        row for row in result["quarantine"] if row["error_reason"] == "malformed_csv"
    ]
    assert [len(row["raw_fields"]) for row in malformed] == [8, 10]
    assert malformed[1]["raw_fields"][-1] == "extra"
    assert json.loads(malformed[0]["parsed_field_snapshot"])["user_session"] is None


def test_sessions_fingerprints_and_utc_expectations(contract):
    silver = fixture_result(INPUTS, contract)["silver"]
    user1 = [row for row in silver if row["user_id"] == 1001]
    assert [row["user_session"] for row in user1] == ["1001-00000001"] * 3 + [
        "1001-00000002"
    ]
    assert [row["source_user_session_valid"] for row in user1] == [
        True,
        False,
        True,
        False,
    ]
    assert user1[3]["price"] == 0
    user2 = [row for row in silver if row["user_id"] == 1002]
    assert {row["user_session"] for row in user2} == {"1002-00000001"}
    assert (
        len({row["event_fingerprint"] for row in silver if row["user_id"] == 1003}) == 5
    )
    # Compact, fixed-order JSON with explicit nulls is the cross-runtime hash contract.
    snapshot = (
        '{"event_time":"2019-10-01 00:00:00 UTC","event_type":"view",'
        '"product_id":"101","category_id":"201",'
        '"category_code":"electronics.phone","brand":"example",'
        '"price":"10.00","user_id":"1001","user_session":"source-session-1"}'
    )
    assert (
        user1[0]["event_fingerprint"] == hashlib.sha256(snapshot.encode()).hexdigest()
    )
    user4 = [row for row in silver if row["user_id"] == 1004]
    assert [row["event_date"] for row in user4] == ["2019-10-31", "2019-11-01"]
    assert user4[0]["user_session"] == user4[1]["user_session"]
    assert user4[0]["brand"] == 'nhãn\nquoted "brand"'
    user5 = [row for row in silver if row["user_id"] == 1005]
    assert len(user5[0]["source_user_session"]) == 129
    assert [row["source_user_session_valid"] for row in user5] == [False] * 3
    assert len({row["user_session"] for row in user5}) == 1


def test_same_snapshot_shuffled_input_and_output(contract, tmp_path):
    shuffled = []
    for source in INPUTS:
        with source.open(encoding="utf-8-sig", newline="") as handle:
            header, *rows = csv.reader(handle)
        random.Random(42).shuffle(rows)
        path = tmp_path / source.name
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(rows)
        shuffled.append(path)
    original = fixture_result(INPUTS, contract)
    rerun = fixture_result(list(reversed(shuffled)), contract)
    assert rerun["silver"] == original["silver"]
    assert rerun["counts"] == original["counts"]
    expected = deepcopy(original)
    expected["silver"].reverse()
    expected["quarantine"].reverse()
    validate_result(original, expected, contract)


@pytest.mark.parametrize(
    "section,field,value",
    [
        ("silver", "event_fingerprint", "wrong"),
        ("silver", "user_session", "source-session-1"),
        ("silver", "event_date", "2019-09-30"),
        ("quarantine", "error_reason", "invalid_price"),
        ("quarantine", "parsed_field_snapshot", "{}"),
    ],
)
def test_validator_rejects_incorrect_result(contract, section, field, value):
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    broken = deepcopy(expected)
    broken[section][0][field] = value
    with pytest.raises(ValueError, match="differs"):
        validate_result(broken, expected, contract)


def cli_args(tmp_path):
    return [
        "--input",
        *map(str, INPUTS),
        "--output",
        str(tmp_path),
        "--config",
        str(CONFIG),
        "--run-id",
        "test",
        "--attempt-id",
        "01",
        "--code-sha",
        "a" * 40,
    ]


def test_cli_manifest_readback_retry_and_tampering(tmp_path):
    before = [path.read_bytes() for path in INPUTS]
    assert main(cli_args(tmp_path)) == 0
    manifest_path = (
        tmp_path / "run_id=test/stage=fixture_contract/attempt_id=01/manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest_main(["--manifest", str(manifest_path)]) == 0
    assert main(cli_args(tmp_path)) == 1  # never overwrite an accepted attempt
    assert (
        manifest_path.read_text(encoding="utf-8")
        == json.dumps(manifest, indent=2) + "\n"
    )
    assert [path.read_bytes() for path in INPUTS] == before
    result = Path(manifest["output_checksums"][0]["uri"])
    result.write_text("{}", encoding="utf-8")
    assert manifest_main(["--manifest", str(manifest_path)]) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("status", "template"),
        ("run_id", None),
        ("code_sha", None),
        ("output_checksums", []),
        ("duration_seconds", float("nan")),
        (
            "counts",
            {
                "etl_input_events": 40,
                "silver_events": 19,
                "duplicates_removed": 2,
                "quarantine_events": 20,
            },
        ),
    ],
)
def test_manifest_rejects_unusable_handoff(tmp_path, field, value):
    assert main(cli_args(tmp_path)) == 0
    path = tmp_path / "run_id=test/stage=fixture_contract/attempt_id=01/manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest[field] = value
    with pytest.raises(ValueError):
        validate_manifest(manifest)


def test_failed_fixture_check_never_publishes_completed_manifest(tmp_path):
    broken_expected = tmp_path / "bad.json"
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    expected["counts"]["silver_events"] += 1
    broken_expected.write_text(json.dumps(expected), encoding="utf-8")
    assert main(cli_args(tmp_path) + ["--expected", str(broken_expected)]) == 1
    assert not list(tmp_path.rglob("manifest.json"))


@pytest.mark.parametrize(
    "content",
    [
        "wrong,header\n",
        "event_time,event_type,product_id,category_id,category_code,brand,price,"
        'user_id,user_session\n"unclosed',
    ],
)
def test_bad_csv_fails_without_publishing(tmp_path, content):
    source = tmp_path / "broken.csv"
    source.write_text(content, encoding="utf-8")
    args = cli_args(tmp_path)
    args[1:3] = [str(source)]
    assert main(args) == 1
    assert not list(tmp_path.rglob("manifest.json"))
