"""Make the ML agreement executable before implementing distributed preparation.

Intuition: a future event must never change what the model knew at training time.
Details: independent expected artifacts pin cutoffs, weighted pairs, cold counts,
indexed labels and evaluation denominators. No model or real test data is read.
"""

from copy import deepcopy
import json
from pathlib import Path
import random

import pytest
import yaml

from common.data_contract import load_contract
from models.protocol import final_window_checksum, load_protocol, validate_protocol
from validate_ml_fixture import (
    evaluate_example,
    fixture_result,
    main,
    prepare_example,
    read_fixture,
)


CONFIG = Path("configs/evaluation_protocol.yaml")
FIXTURE = Path("tests/fixtures/silver_ml_fixture.json")
EXPECTED = Path("tests/fixtures/silver_ml_expected.json")


@pytest.fixture
def protocol():
    return load_protocol(CONFIG)


@pytest.fixture
def contract():
    return load_contract(Path("configs/data_contract.yaml"))


@pytest.fixture
def fixture(contract):
    return read_fixture(FIXTURE, contract)


def test_full_expected_artifacts(protocol, fixture):
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    assert fixture_result(fixture, protocol) == expected


def test_time_then_weight_then_mapping(protocol, fixture):
    result = fixture_result(fixture, protocol)["development"]
    assert result["train_interactions"][:2] == [
        {"user_idx": 0, "item_idx": 0, "preference": 4.0},  # 1 view + 1 cart
        {"user_idx": 0, "item_idx": 1, "preference": 8.0},  # purchase + tied cart
    ]
    # A remove-only user/item is cold even though its ID occurs in train Silver.
    assert [row["user_id"] for row in result["user_map"]] == [
        3000000001,
        3000000002,
        3000000006,
    ]
    assert [row["product_id"] for row in result["item_map"]] == [
        4000000001,
        4000000002,
        4000000003,
    ]
    assert all(row["user_id"] > 2**31 - 1 for row in result["user_map"])
    assert result["candidate_item_indices"] == [0, 1, 2]
    assert result["k_effective"] == 3  # K=10, only three eligible train items.


def test_cutoff_events_belong_to_one_split(protocol, fixture):
    result = fixture_result(fixture, protocol)
    dev = result["development"]["splits"]
    final = result["final_synthetic"]["splits"]
    assert "train_start" in dev["train"]
    assert "train_last_second" in dev["train"]
    assert "dev_start_repeat_purchase" in dev["holdout"]
    assert "dev_last_second_view" in dev["holdout"]
    assert "final_start" in final["holdout"]
    assert "final_last_second" in final["holdout"]
    assert not set(dev["train"]) & set(dev["holdout"])
    assert not set(final["train"]) & set(final["holdout"])
    assert set(final["train"]) == set(dev["train"]) | set(dev["holdout"])


def test_future_weighted_events_cannot_create_train_ids(protocol, fixture):
    windows = protocol["windows"]
    before = prepare_example(
        fixture["records"],
        windows["development_train"],
        windows["development_holdout"],
        protocol,
    )
    changed = deepcopy(fixture["records"])
    for row in changed:
        if row["case"].startswith("dev_"):
            row["event"].update(
                event_type="purchase", user_id=9999999999, product_id=8888888888
            )
    after = prepare_example(
        changed, windows["development_train"], windows["development_holdout"], protocol
    )
    for name in (
        "train_interactions",
        "user_map",
        "item_map",
        "candidate_item_indices",
    ):
        assert after[name] == before[name]


def test_duplicate_purchases_and_cold_counts_precede_eligibility(protocol, fixture):
    result = fixture_result(fixture, protocol)["development"]
    assert result["labels"] == [
        {"user_idx": 0, "relevant": [0]},
        {"user_idx": 1, "relevant": [2]},
    ]
    counts = result["counts"]
    assert counts["purchase_events"] == 7
    assert counts["distinct_purchase_pairs"] == 6
    assert counts["cold_user_pairs"] == 2
    assert counts["cold_item_pairs"] == 3
    assert counts["both_cold_pairs"] == 1
    assert counts["eligible_pairs"] == 2
    assert counts["evaluation_users"] == 2
    # Known user 6 has only a cold-item label, so is outside the primary population.
    assert result["evaluation_users"] == [0, 1]


def test_missing_prediction_stays_in_the_denominator(protocol, fixture):
    evaluated = fixture_result(fixture, protocol)["development_evaluation"]
    assert evaluated["paired_predictions"][1]["predicted"] == []
    assert evaluated["metrics"] == {
        "evaluation_users": 2,
        "missing_prediction_users": 1,
        "map_at_k": 0.25,
        "recall_at_k": 0.5,
        "catalog_coverage_at_k": 1.0,
    }


def test_extra_generated_users_do_not_inflate_catalog_coverage(protocol, fixture):
    prepared = fixture_result(fixture, protocol)["development"]
    evaluated = evaluate_example(
        prepared,
        [
            {"user_idx": 0, "predicted": [0]},
            {"user_idx": 2, "predicted": [1, 2]},
        ],
        10,
    )
    assert evaluated["metrics"]["catalog_coverage_at_k"] == pytest.approx(1 / 3)
    assert evaluated["metrics"]["evaluation_users"] == 2


def test_average_precision_and_recall_use_different_denominators(protocol, fixture):
    prepared = fixture_result(fixture, protocol)["development"]
    prepared["labels"][0]["relevant"] = [0, 2]
    metrics = evaluate_example(prepared, [{"user_idx": 0, "predicted": [0]}], 1)[
        "metrics"
    ]
    # User 0: AP@1=1/1, recall@1=1/2. User 1 contributes zero to both means.
    assert metrics["map_at_k"] == 0.5
    assert metrics["recall_at_k"] == 0.25


def test_shuffling_preserves_all_artifacts(protocol, fixture):
    shuffled = deepcopy(fixture)
    random.Random(42).shuffle(shuffled["records"])
    assert fixture_result(shuffled, protocol) == fixture_result(fixture, protocol)


def test_aggregated_overflow_fails_before_mapping(protocol, fixture):
    protocol["event_weights"].update(view=1e308, cart=1e308)
    windows = protocol["windows"]
    with pytest.raises(ValueError, match="aggregated preferences"):
        prepare_example(
            fixture["records"],
            windows["development_train"],
            windows["development_holdout"],
            protocol,
        )


def test_unweighted_only_sample_cannot_create_maps(protocol, fixture):
    records = [
        row
        for row in fixture["records"]
        if row["event"]["event_type"] == "remove_from_cart"
    ]
    windows = protocol["windows"]
    with pytest.raises(ValueError, match="aggregated preferences"):
        prepare_example(
            records,
            windows["development_train"],
            windows["development_holdout"],
            protocol,
        )


@pytest.mark.parametrize(
    "predictions",
    [
        [{"user_idx": 0, "predicted": [4000000001]}],
        [{"user_idx": 0, "predicted": [0, 0]}],
        [{"user_idx": 99, "predicted": [0]}],
        [{"user_idx": 0, "predicted": [True]}],
        [{"user_idx": 0, "predicted": [0]}, {"user_idx": 0, "predicted": [1]}],
    ],
)
def test_invalid_indexed_predictions_fail(protocol, fixture, predictions):
    prepared = fixture_result(fixture, protocol)["development"]
    with pytest.raises(ValueError, match="predictions require"):
        evaluate_example(prepared, predictions, 10)


@pytest.mark.parametrize(
    "path,value",
    [
        (("k",), 0),
        (("k",), True),
        (("timezone",), "Asia/Bangkok"),
        (("silver_contract_version",), "2.0.0"),
        (("strategy",), "tuning"),
        (("missing_predictions",), "drop"),
        (("event_weights", "view"), float("nan")),
        (("event_weights", "view"), -1),
        (("event_weights", "purchase"), 0),
        (("event_weights", "remove_from_cart"), 1),
        (("windows", "development_train", "end"), "2019-11-02T00:00:00Z"),
        (("windows", "development_train", "start"), "2019-10-01T00:00:00"),
        (("final_test_policy", "window_sha256"), "0" * 64),
        (("final_test_policy", "development_access"), True),
        (("final_test_policy", "use_for_model_selection"), True),
        (("final_test_policy", "required_freeze"), []),
        (("final_test_policy", "data_sha256"), "not-a-checksum"),
    ],
)
def test_protocol_rejects_ambiguous_or_unsafe_policies(protocol, contract, path, value):
    target = protocol
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ValueError):
        validate_protocol(protocol, contract)


def test_final_window_seal_is_explicit_metadata(protocol):
    assert (
        final_window_checksum(protocol)
        == "cd5240e8f643f4ceff22f0db964b273cc00e9f94a97a02dad4cdd4bdc41ea02c"
    )
    assert protocol["status"] == "pending_consumer_review"
    assert protocol["final_test_policy"]["data_sha256"] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("user_id", True),
        ("product_id", 2**63),
        ("price", float("inf")),
        ("event_date", "2019-10-02"),
        ("event_time", "2019-12-01T00:00:00Z"),
        ("event_fingerprint", "raw-id"),
        ("source_user_session_valid", "true"),
    ],
)
def test_fixture_rejects_invalid_silver_rows(contract, fixture, tmp_path, field, value):
    fixture["records"][0]["event"][field] = value
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(fixture), encoding="utf-8")
    with pytest.raises(ValueError):
        read_fixture(path, contract)


def test_fixture_requires_full_schema_and_unique_fingerprints(
    contract, fixture, tmp_path
):
    duplicate = deepcopy(fixture["records"][0])
    duplicate["case"] = "duplicate_fingerprint"
    fixture["records"].append(duplicate)
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(fixture), encoding="utf-8")
    with pytest.raises(ValueError, match="fingerprints must be unique"):
        read_fixture(path, contract)
    fixture["records"].pop()
    del fixture["records"][0]["event"]["brand"]
    path.write_text(json.dumps(fixture), encoding="utf-8")
    with pytest.raises(ValueError, match="schema mismatch"):
        read_fixture(path, contract)


def test_cli_is_read_only_and_rejects_real_data_or_wrong_expected(fixture, tmp_path):
    before = [p.read_bytes() for p in (CONFIG, FIXTURE, EXPECTED)]
    assert main([]) == 0
    assert [p.read_bytes() for p in (CONFIG, FIXTURE, EXPECTED)] == before
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    expected["development"]["counts"]["evaluation_users"] = 1
    bad_expected = tmp_path / "wrong.json"
    bad_expected.write_text(json.dumps(expected), encoding="utf-8")
    assert main(["--expected", str(bad_expected)]) == 1
    fixture["scope"] = "real_final_test"
    real_marker = tmp_path / "real.json"
    real_marker.write_text(json.dumps(fixture), encoding="utf-8")
    assert main(["--input", str(real_marker)]) == 1
    assert not list(tmp_path.rglob("manifest.json"))


def test_load_protocol_reports_changed_seal(protocol, tmp_path):
    # Keep chronology valid while moving the sealed boundary: the seal must catch it.
    cutoff = "2019-11-16T00:00:00Z"
    protocol["windows"]["development_holdout"]["end"] = cutoff
    protocol["windows"]["final_train"]["end"] = cutoff
    protocol["windows"]["final_test"]["start"] = cutoff
    path = tmp_path / "changed.yaml"
    path.write_text(yaml.safe_dump(protocol), encoding="utf-8")
    with pytest.raises(ValueError, match="window checksum mismatch"):
        load_protocol(path)
