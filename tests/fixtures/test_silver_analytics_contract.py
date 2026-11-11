import csv
import json
from pathlib import Path

import yaml

from analytics.contract import validate_analytics_config
from analytics.rfm import (
    _higher_is_better,
    _lower_is_better,
    compute_rfm_summary,
)

FIXTURE = Path("tests/fixtures/silver_fixture.csv")
EXPECTED = Path("tests/fixtures/silver_expected.json")
ANALYTICS_CONFIG = Path("configs/analytics.yaml")


def load_fixture_rows():
    with FIXTURE.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_silver_fixture_matches_expected_rfm_and_funnel():
    rows = load_fixture_rows()
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))

    actual = compute_rfm_summary(rows, reference_date=expected["reference_date"])

    assert actual["reference_date"] == expected["reference_date"]
    assert actual["study_window"] == expected["study_window"]
    assert actual["rfm"] == expected["rfm"]
    assert actual["funnel"] == expected["funnel"]


def test_study_window_override_still_matches_contract():
    rows = load_fixture_rows()
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))

    actual = compute_rfm_summary(
        rows,
        reference_date=expected["reference_date"],
        study_window=expected["study_window"],
    )

    assert actual["study_window"] == expected["study_window"]
    assert actual["rfm"] == expected["rfm"]
    assert actual["funnel"] == expected["funnel"]


def test_rfm_uses_full_date_difference_and_distinct_purchase_sessions():
    rows = [
        {
            "event_time": "2019-10-31T10:00:00Z",
            "event_date": "2019-10-31",
            "event_type": "purchase",
            "user_id": "10",
            "user_session": "s1",
            "price": "10",
        },
        {
            "event_time": "2019-10-31T10:05:00Z",
            "event_date": "2019-10-31",
            "event_type": "purchase",
            "user_id": "10",
            "user_session": "s1",
            "price": "10",
        },
        {
            "event_time": "2019-11-01T10:00:00Z",
            "event_date": "2019-11-01",
            "event_type": "purchase",
            "user_id": "10",
            "user_session": "s2",
            "price": "10",
        },
    ]

    result = compute_rfm_summary(rows, reference_date="2019-12-01")

    assert result["rfm"] == [
        {
            "user_id": 10,
            "recency_days": 30,
            "frequency": 2,
            "monetary": 30.0,
            "r_score": 2,
            "f_score": 2,
            "m_score": 2,
            "rfm_score": "222",
        }
    ]


def test_rfm_threshold_boundaries_are_inclusive_and_tie_preserving():
    assert [
        _lower_is_better(value, [7, 14, 21, 30]) for value in [7, 14, 21, 30, 31]
    ] == [5, 4, 3, 2, 1]
    assert [
        _higher_is_better(value, [10, 50, 150, 300])
        for value in [10, 50, 150, 300, 301]
    ] == [2, 3, 4, 5, 5]


def test_output_metadata_preserves_contract_and_source_identity():
    result = compute_rfm_summary(
        [],
        reference_date="2019-12-01",
        contract_version="m3.contract.v1",
        source_manifest_id="silver-manifest-01",
        run_id="run-01",
    )

    assert result["metadata"]["contract_version"] == "m3.contract.v1"
    assert result["metadata"]["source_manifest_id"] == "silver-manifest-01"
    assert result["metadata"]["run_id"] == "run-01"
    assert "thresholds" in result["metadata"]


def test_analytics_config_contract_is_valid():
    config = yaml.safe_load(ANALYTICS_CONFIG.read_text(encoding="utf-8"))

    validate_analytics_config(config)
