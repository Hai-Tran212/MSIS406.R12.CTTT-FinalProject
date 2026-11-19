"""Check history priority and fallback against small, independent calculations."""

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pyspark.sql import functions as F

from common.storage import file_reference, read_json
from models import prepare_training_data, run_history_popularity as stage
from models.history_popularity import (
    DEFAULT_LIMITS,
    check_workload,
    fit_history_popularity,
    load_history_config,
)
from models.ranking import evaluate_ranking


@pytest.fixture(scope="module")
def history_data(spark):
    train = spark.createDataFrame(
        [
            (0, 0, 2.0),
            (0, 1, 2.0),
            (1, 2, 10.0),
            (1, 3, 9.0),
            (1, 4, 8.0),
            (1, 0, 1.0),
            (4, 2, 1.0),
        ],
        "user_idx int, item_idx int, preference double",
    )
    catalog = spark.createDataFrame(
        [
            (300, 0),
            (100, 1),
            (200, 2),
            (400, 3),
            (500, 4),
        ],
        "product_id long, item_idx int",
    )
    users = spark.createDataFrame([(0,), (1,), (2,), (4,)], "user_idx int")
    return train, catalog, users


@pytest.fixture(scope="module")
def history_result(history_data):
    scores, predictions = fit_history_popularity(*history_data, 3)
    scores, predictions = scores.persist(), predictions.persist()
    yield scores, predictions
    predictions.unpersist()
    scores.unpersist()


def test_history_priority_ties_empty_history_and_duplicate_fallback(history_result):
    scores, predictions = history_result
    assert {row.item_idx: row.score for row in scores.collect()} == {
        0: 3.0,
        1: 2.0,
        2: 11.0,
        3: 9.0,
        4: 8.0,
    }
    actual = {
        row.user_idx: [(x.item_idx, x.score) for x in row.recommendations]
        for row in predictions.collect()
    }
    assert actual == {
        0: [(1, 6.0), (0, 5.0), (2, 3.0)],  # Raw-ID tie, history before popular item.
        1: [(2, 6.0), (3, 5.0), (4, 4.0)],  # More than K history items.
        2: [(2, 3.0), (3, 2.0), (4, 1.0)],  # No history: complete fallback.
        4: [(2, 6.0), (3, 2.0), (4, 1.0)],  # Popular history item occurs only once.
    }


def test_shared_evaluation_and_missing_zero_denominator(
    spark, history_data, history_result
):
    _, catalog, users = history_data
    labels = spark.createDataFrame(
        [
            (0, [2]),
            (1, [4]),
            (2, [1]),
            (4, [2, 4]),
        ],
        "user_idx int, relevant array<int>",
    )
    _, report = evaluate_ranking(history_result[1], labels, users, catalog, 3)
    assert report["map_at_k"] == pytest.approx(3 / 8)
    assert report["recall_at_k"] == pytest.approx(3 / 4)
    assert report["catalog_coverage_at_k"] == 1
    _, missing = evaluate_ranking(
        history_result[1].filter("user_idx != 4"), labels, users, catalog, 3
    )
    assert missing["evaluation_users"] == 4
    assert missing["missing_prediction_users"] == 1
    assert missing["map_at_k"] == pytest.approx(1 / 6)
    assert missing["recall_at_k"] == pytest.approx(1 / 2)


def test_order_is_stable_after_repartition(history_data, history_result):
    train, catalog, users = history_data
    _, changed = fit_history_popularity(
        train.repartition(3), catalog.repartition(2), users.repartition(2), 3
    )
    assert (
        changed.orderBy("user_idx").collect()
        == history_result[1].orderBy("user_idx").collect()
    )


def test_effective_k_preserves_small_catalog(history_data):
    _, predictions = fit_history_popularity(*history_data, 10)
    for row in predictions.collect():
        assert len(row.recommendations) == 5
        assert len({x.item_idx for x in row.recommendations}) == 5


@pytest.mark.parametrize("damage", ["duplicate", "nan", "unknown_item"])
def test_invalid_train_pairs_are_rejected(history_data, damage):
    train, catalog, users = history_data
    if damage == "duplicate":
        train = train.unionByName(train.limit(1))
    elif damage == "nan":
        train = train.withColumn("preference", F.lit(float("nan")))
    else:
        catalog = catalog.filter("item_idx != 1")
    with pytest.raises(ValueError, match="duplicate|preferences|catalog mismatch"):
        fit_history_popularity(train, catalog, users, 3)


@pytest.mark.parametrize("values", [(100001, 1, 1), (1, 1001, 1000)])
def test_local_caps_are_checked_before_candidate_expansion(values):
    with pytest.raises(ValueError, match="limit"):
        check_workload(*values, 10, DEFAULT_LIMITS)


@pytest.mark.parametrize(
    "change",
    [
        {"history_order": "recency"},
        {"score": "purchase_probability"},
        {"generation_scope": "all_train_users"},
        {"limits": {"max_train_interactions": 200000, "max_scoring_pairs": 1000000}},
    ],
)
def test_config_cannot_silently_change_semantics_or_budget(tmp_path, change):
    import yaml

    config = load_history_config("configs/history_popularity.yaml")
    config.update(change)
    path = tmp_path / "unsupported.yaml"
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match="unsupported|limits"):
        load_history_config(path)


def test_stage_disk_readback_provenance_and_immutable_attempt(
    spark, upstream, tmp_path, monkeypatch
):
    prep_args = SimpleNamespace(
        input=str(upstream[0]),
        input_manifest=str(upstream[1]),
        output=str(tmp_path / "prepared"),
        config="configs/evaluation_protocol.yaml",
        run_id="history-fixture",
        attempt_id="01",
        code_sha="a" * 40,
    )
    prep = prepare_training_data.run_stage(spark, prep_args)
    args = SimpleNamespace(
        input=prep["output_uri"],
        input_manifest=str(Path(prep["output_uri"]) / "manifest.json"),
        output=str(tmp_path / "history"),
        config="configs/history_popularity.yaml",
        run_id="history-fixture",
        attempt_id="01",
        code_sha="b" * 40,
    )
    manifest = stage.run_stage(spark, args)
    assert manifest["generation_scope"] == "evaluation_users"
    assert manifest["counts"] == {
        "train_users": 3,
        "train_interactions": 6,
        "candidate_items": 3,
        "generated_users": 2,
        "evaluation_users": 2,
        "missing_prediction_users": 0,
        "candidate_pairs": 6,
        "fallback_pairs": 6,
    }
    report = stage.read_back(spark, manifest)
    assert report["map_at_k"] == pytest.approx(0.5)
    assert report["recall_at_k"] == report["catalog_coverage_at_k"] == 1
    assert manifest["final_test_data_read"] is False
    with pytest.raises(FileExistsError):
        stage.run_stage(spark, args)
    altered = deepcopy(manifest)
    altered["generation_scope"] = "all_train_users"
    with pytest.raises(ValueError, match="development history"):
        stage.validate_history_manifest(altered)
    altered = deepcopy(manifest)
    altered["implementation_files"][0]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="implementation identity"):
        stage.validate_history_manifest(altered)
    metrics = Path(manifest["metrics"]["uri"])
    original = metrics.read_bytes()
    wrong = read_json(str(metrics))
    wrong["map_at_k"] = 0.99
    metrics.write_text(json.dumps(wrong))
    with pytest.raises(ValueError, match="checksum"):
        stage.validate_history_manifest(manifest)
    altered = deepcopy(manifest)
    altered["metrics"] = file_reference(str(metrics))
    with pytest.raises(ValueError, match="recomputed metric"):
        stage.read_back(spark, altered)
    metrics.write_bytes(original)

    def fail_readback(*_):
        raise ValueError("injected read-back failure")

    monkeypatch.setattr(stage, "read_back", fail_readback)
    args.attempt_id = "02"
    with pytest.raises(ValueError, match="read-back failure"):
        stage.run_stage(spark, args)
    assert not list(Path(args.output).rglob("attempt_id=02/manifest.json"))


def test_stage_caps_reject_metadata_before_upstream_payload_access(
    tmp_path, monkeypatch
):
    metadata = tmp_path / "oversized.json"
    metadata.write_text(
        json.dumps(
            {
                "counts": {
                    "train_interactions": 100001,
                    "evaluation_users": 78,
                    "train_items": 11188,
                }
            }
        )
    )
    monkeypatch.setattr(
        stage, "preparation_input", lambda *_: pytest.fail("must guard first")
    )
    args = SimpleNamespace(
        input=str(tmp_path / "prepared"),
        input_manifest=str(metadata),
        output=str(tmp_path / "output"),
        config="configs/history_popularity.yaml",
        run_id="guard",
        attempt_id="01",
        code_sha="c" * 40,
    )
    fake_spark = SimpleNamespace(sparkContext=SimpleNamespace(master="local[2]"))
    with pytest.raises(ValueError, match="interactions exceed"):
        stage.run_stage(fake_spark, args)
    assert not Path(args.output).exists()


def test_cli_rejects_remote_and_final_test_before_spark(monkeypatch):
    monkeypatch.setattr(stage, "create_local_spark", lambda *_: pytest.fail("no Spark"))
    args = [
        "--input",
        "gs://unapproved/prepared",
        "--input-manifest",
        "manifest.json",
        "--output",
        "artifacts/unused",
        "--config",
        "configs/history_popularity.yaml",
        "--run-id",
        "guard",
        "--attempt-id",
        "01",
        "--code-sha",
        "d" * 40,
    ]
    assert stage.main(args) == 1
    with pytest.raises(SystemExit):
        stage.main(args + ["--mode", "final_test"])
