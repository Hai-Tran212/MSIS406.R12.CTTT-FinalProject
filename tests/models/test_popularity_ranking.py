"""Check ranking semantics against independent arithmetic, then exercise disk I/O.

Intuition: a useful baseline must be simple enough to calculate by hand. M02's
train sums tie at nine, while its two labels appear at ranks one and three.
The tests also remove predictions and corrupt artifacts to expose false passes.
Schema: all examples are bounded synthetic DataFrames with explicit SQL types.
"""

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

from pyspark.sql import functions as F
from pyspark.sql.readwriter import DataFrameReader
import pytest

from common.storage import read_json
from models import prepare_training_data, run_popularity
from models.popularity import fit_popularity, load_popularity_config
from models.ranking import RECOMMENDATIONS, evaluate_ranking


EXPECTED = json.loads(Path("tests/fixtures/popularity_expected.json").read_text())
PREDICTIONS = f"user_idx int, recommendations {RECOMMENDATIONS}"


@pytest.fixture(scope="module")
def baseline(prepared):
    frames, _ = prepared
    scores, predictions = fit_popularity(
        frames["train_interactions"],
        frames["item_mapping"],
        frames["user_mapping"].select("user_idx"),
        10,
    )
    scores, predictions = scores.persist(), predictions.persist()
    yield scores, predictions
    predictions.unpersist()
    scores.unpersist()


def evaluate(predictions, frames, k=10):
    return evaluate_ranking(
        predictions,
        frames["development_labels"],
        frames["evaluation_users"],
        frames["item_mapping"],
        k,
    )


def test_train_scores_and_metrics_match_hand_calculation(baseline, prepared):
    scores, predictions = baseline
    assert [row.asDict() for row in scores.orderBy("item_idx").collect()] == EXPECTED[
        "item_scores"
    ]
    rows = predictions.orderBy("user_idx").collect()
    assert len(rows) == 3
    for row in rows:
        assert [entry.item_idx for entry in row.recommendations] == EXPECTED[
            "predicted_items"
        ]
    per_user, report = evaluate(predictions, prepared[0])
    assert report == pytest.approx(EXPECTED["report"])
    assert [row.asDict() for row in per_user.orderBy("user_idx").collect()] == EXPECTED[
        "per_user"
    ]


def test_ties_follow_raw_product_id_after_repartition(prepared):
    frames, _ = prepared
    # Intentionally disconnect raw-ID order from indexed-ID order.
    catalog = frames["item_mapping"].withColumn(
        "product_id",
        F.when(F.col("item_idx") == 0, F.lit(9000000000)).otherwise(
            F.col("product_id")
        ),
    )
    _, predictions = fit_popularity(
        frames["train_interactions"].repartition(3),
        catalog.repartition(2),
        frames["evaluation_users"],
        10,
    )
    assert [row.item_idx for row in predictions.first().recommendations] == [1, 0, 2]


def test_missing_lists_and_extra_users_do_not_change_population(spark, prepared):
    frames, _ = prepared
    predictions = spark.createDataFrame(
        [
            (0, [(1, 3.0), (0, 2.0), (2, 1.0)]),
            (2, [(2, 1.0)]),  # Generated user outside the frozen evaluation population.
        ],
        PREDICTIONS,
    )
    _, report = evaluate(predictions, frames)
    reference = json.loads(Path("tests/fixtures/silver_ml_expected.json").read_text())[
        "development_evaluation"
    ]["metrics"]
    for key, value in reference.items():
        assert report[key] == pytest.approx(value)
    short = predictions.withColumn("recommendations", F.slice("recommendations", 1, 1))
    _, report = evaluate(short, frames, k=1)
    assert report["catalog_coverage_at_k"] == pytest.approx(1 / 3)
    assert report["map_at_k"] == report["recall_at_k"] == 0.0
    empty = spark.createDataFrame([(0, []), (1, [])], PREDICTIONS)
    _, report = evaluate(empty, frames)
    assert report["missing_prediction_users"] == 2
    assert (
        report["map_at_k"]
        == report["recall_at_k"]
        == report["catalog_coverage_at_k"]
        == 0.0
    )
    _, absent = evaluate(empty.limit(0), frames)
    assert absent["generated_users"] == 0
    assert absent["missing_prediction_users"] == 2
    assert absent["map_at_k"] == absent["recall_at_k"] == 0.0


def test_ap_and_recall_keep_different_denominators_at_one(spark):
    users = spark.createDataFrame([(0,), (1,)], "user_idx int")
    labels = spark.createDataFrame(
        [(0, [0, 2]), (1, [2])], "user_idx int, relevant array<int>"
    )
    catalog = spark.createDataFrame(
        [(4000000001, 0), (4000000003, 2)], "product_id long, item_idx int"
    )
    predictions = spark.createDataFrame([(0, [(0, 1.0)])], PREDICTIONS)
    _, report = evaluate_ranking(predictions, labels, users, catalog, 1)
    assert report["map_at_k"] == 0.5
    assert report["recall_at_k"] == 0.25
    _, partial = evaluate_ranking(predictions, labels, users, catalog, 10)
    assert partial["k_effective"] == 2
    assert partial["map_at_k"] == partial["recall_at_k"] == 0.25


@pytest.mark.parametrize(
    "entries",
    [
        [(0, 2.0), (0, 1.0)],  # Duplicate candidate.
        [(99, 1.0)],  # Unknown candidate.
        [(0, 1.0), (1, 2.0)],  # Scores ascend.
        [(1, 1.0), (0, 1.0)],  # Raw-ID tie order is reversed.
        [(0, float("nan"))],
        [(0, None)],
        [None],
        None,
        [(0, 4.0), (1, 3.0), (2, 2.0), (99, 1.0)],
    ],
)
def test_bad_predictions_fail_instead_of_being_repaired(spark, prepared, entries):
    predictions = spark.createDataFrame([(0, entries)], PREDICTIONS)
    with pytest.raises(ValueError, match="predictions"):
        evaluate(predictions, prepared[0])


@pytest.mark.parametrize(
    "damage", ["duplicate_user", "missing_label", "cold_label", "duplicate_label"]
)
def test_population_and_label_integrity(spark, prepared, baseline, damage):
    frames = dict(prepared[0])
    if damage == "duplicate_user":
        frames["evaluation_users"] = frames["evaluation_users"].unionByName(
            frames["evaluation_users"]
        )
    elif damage == "missing_label":
        frames["development_labels"] = frames["development_labels"].filter(
            "user_idx = 0"
        )
    else:
        values = [99] if damage == "cold_label" else [0, 0]
        frames["development_labels"] = spark.createDataFrame(
            [(0, values), (1, [2])], "user_idx int, relevant array<int>"
        )
    with pytest.raises(ValueError, match="users|labels"):
        evaluate(baseline[1], frames)


@pytest.mark.parametrize("damage", ["overflow", "duplicate", "catalog"])
def test_bad_train_data_cannot_change_the_baseline_catalog(prepared, damage):
    frames, _ = prepared
    train = frames["train_interactions"]
    if damage == "overflow":
        train = train.withColumn("preference", F.lit(1e308))
    elif damage == "duplicate":
        train = train.unionByName(train.limit(1))
    else:
        train = train.filter("item_idx != 2")
    with pytest.raises(ValueError, match="aggregated score|duplicate|catalog mismatch"):
        fit_popularity(train, frames["item_mapping"], frames["evaluation_users"], 10)


def test_preparation_to_baseline_disk_pipeline(spark, upstream, tmp_path, monkeypatch):
    prep_args = SimpleNamespace(
        input=str(upstream[0]),
        input_manifest=str(upstream[1]),
        output=str(tmp_path / "prepared"),
        config="configs/evaluation_protocol.yaml",
        run_id="synthetic",
        attempt_id="01",
        code_sha="a" * 40,
    )
    prepared = prepare_training_data.run_stage(spark, prep_args)
    args = SimpleNamespace(
        input=prepared["output_uri"],
        input_manifest=str(Path(prepared["output_uri"]) / "manifest.json"),
        output=str(tmp_path / "baseline"),
        config="configs/popularity.yaml",
        run_id="synthetic",
        attempt_id="01",
        code_sha="b" * 40,
    )
    original_read = DataFrameReader.parquet

    def prepared_only(reader, *paths, **options):
        assert all(
            not Path(path).resolve().is_relative_to(upstream[0]) for path in paths
        )
        return original_read(reader, *paths, **options)

    monkeypatch.setattr(DataFrameReader, "parquet", prepared_only)
    manifest = run_popularity.run_stage(spark, args)
    assert manifest["final_test_data_read"] is False
    assert read_json(manifest["metrics"]["uri"]) == pytest.approx(EXPECTED["report"])
    run_popularity.validate_popularity_manifest(manifest)
    receipt = Path(manifest["output_uri"]) / "manifest.json"
    before = receipt.read_bytes()
    with pytest.raises(FileExistsError):
        run_popularity.run_stage(spark, args)
    assert receipt.read_bytes() == before
    # A metrics edit invalidates the receipt even when the edited value is plausible.
    metrics = Path(manifest["metrics"]["uri"])
    changed = read_json(metrics.as_posix())
    changed["map_at_k"] = 0.5
    metrics.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="checksum"):
        run_popularity.validate_popularity_manifest(manifest)

    def fail_readback(*_):
        raise ValueError("injected read-back failure")

    monkeypatch.setattr(run_popularity, "validate_outputs", fail_readback)
    retry = deepcopy(args)
    retry.attempt_id = "02"
    with pytest.raises(ValueError, match="read-back failure"):
        run_popularity.run_stage(spark, retry)
    assert not list(Path(args.output).rglob("attempt_id=02/manifest.json"))


def test_config_and_cli_do_not_enable_other_experiments(tmp_path, monkeypatch):
    assert (
        load_popularity_config("configs/popularity.yaml")["score"]
        == "sum_train_preference"
    )
    config = tmp_path / "bad.yaml"
    config.write_text("algorithm: purchase_count\n")
    with pytest.raises(ValueError, match="unsupported popularity"):
        load_popularity_config(config)
    monkeypatch.setattr(
        run_popularity,
        "create_stage_spark",
        lambda *_: pytest.fail("must reject remote input before Spark"),
    )
    args = [
        "--input",
        "gs://unapproved/prepared",
        "--input-manifest",
        "manifest.json",
        "--output",
        "artifacts",
        "--config",
        "configs/popularity.yaml",
        "--run-id",
        "test",
        "--attempt-id",
        "01",
        "--code-sha",
        "b" * 40,
    ]
    assert run_popularity.main(args) == 1
    with pytest.raises(SystemExit):
        run_popularity.main(args + ["--mode", "final_test"])
