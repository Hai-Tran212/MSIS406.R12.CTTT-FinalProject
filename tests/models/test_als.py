"""Exercise ALS behavior without turning floating-point scores into golden files.

Intuition: a seeded baseline is testable through contracts and persistence, not
by requiring its fitted scores to be identical across machines or Spark builds.
Schema: the same tiny M02 prepared tables feed both ALS and popularity; all cold
users and forced tie/invalid-score cases below are synthetic test inputs.
Pipeline: fit -> verify dot products -> save/load -> rank -> shared evaluation;
then run the complete artifact pipeline and inject failures before publication.
"""

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

from pyspark.ml.recommendation import ALSModel
from pyspark.sql import functions as F
import pytest
import yaml

from common.storage import read_json
from models import als, prepare_training_data, run_als
from models.ranking import evaluate_ranking, validate_predictions


@pytest.fixture(scope="module")
def config():
    return als.load_als_config("configs/als.yaml")


@pytest.fixture(scope="module")
def model(prepared, config):
    frames, _ = prepared
    return als.fit_als(frames["train_interactions"], frames["item_mapping"], config)


def test_factors_and_scores_match_a_dot_product(model, prepared, config):
    frames, counts = prepared
    assert model.rank == config["parameters"]["rank"]
    users = {row.id: row.features for row in model.userFactors.collect()}
    items = {row.id: row.features for row in model.itemFactors.collect()}
    assert set(users) == {0, 1, 2}
    assert len(items) == counts["train_items"] == 3
    pairs = frames["evaluation_users"].crossJoin(
        frames["item_mapping"].select("item_idx")
    )
    for row in model.transform(pairs).collect():
        expected = sum(a * b for a, b in zip(users[row.user_idx], items[row.item_idx]))
        assert row.prediction == pytest.approx(expected, rel=1e-5, abs=1e-6)


def test_model_roundtrip_and_shared_evaluator(model, prepared, config, tmp_path):
    frames, _ = prepared
    users, catalog = frames["user_mapping"].select("user_idx"), frames["item_mapping"]
    uri = (tmp_path / "model").as_posix()
    model.write().save(uri)
    restored = ALSModel.load(uri)
    als.validate_model_readback(model, restored, users, catalog)
    original, _ = als.recommend_als(model, users, catalog, 10, 100)
    loaded, diagnostics = als.recommend_als(restored, users, catalog, 10, 100)
    assert diagnostics == {
        "requested_users": 3,
        "cold_generation_users": 0,
        "scored_pairs": 9,
    }
    before = original.orderBy("user_idx").collect()
    after = loaded.orderBy("user_idx").collect()
    for left, right in zip(before, after):
        assert [row.item_idx for row in left.recommendations] == [
            row.item_idx for row in right.recommendations
        ]
        assert [row.score for row in left.recommendations] == pytest.approx(
            [row.score for row in right.recommendations]
        )
    per_user, report = evaluate_ranking(
        loaded, frames["development_labels"], frames["evaluation_users"], catalog, 10
    )
    assert per_user.count() == report["evaluation_users"] == 2
    assert report["generated_users"] == 3
    assert report["missing_prediction_users"] == 0
    assert report["recall_at_k"] == report["catalog_coverage_at_k"] == 1.0
    assert 0 <= report["map_at_k"] <= 1


def test_tie_at_k_boundary_uses_raw_product_id(model, prepared, monkeypatch):
    frames, _ = prepared
    monkeypatch.setattr(
        model, "transform", lambda pairs: pairs.withColumn("prediction", F.lit(1.0))
    )
    catalog = (
        frames["item_mapping"]
        .withColumn(
            "product_id",
            F.when(F.col("item_idx") == 0, F.lit(9000000000)).otherwise(
                F.col("product_id")
            ),
        )
        .repartition(2)
    )
    predictions, _ = als.recommend_als(
        model, frames["evaluation_users"], catalog, 1, 100
    )
    validate_predictions(predictions, catalog, 1)
    assert all(row.recommendations[0].item_idx == 1 for row in predictions.collect())


def test_cold_users_keep_their_zero_contribution(spark, model, prepared):
    catalog = prepared[0]["item_mapping"]
    users = spark.createDataFrame([(0,), (99,)], "user_idx int")
    labels = spark.createDataFrame(
        [(0, [0]), (99, [1])], "user_idx int, relevant array<int>"
    )
    predictions, diagnostics = als.recommend_als(model, users, catalog, 10, 100)
    _, report = evaluate_ranking(predictions, labels, users, catalog, 10)
    assert (
        diagnostics["cold_generation_users"] == report["missing_prediction_users"] == 1
    )
    assert report["evaluation_users"] == 2
    assert report["recall_at_k"] == 0.5
    cold_only = users.filter("user_idx = 99")
    predictions, _ = als.recommend_als(model, cold_only, catalog, 10, 100)
    _, report = evaluate_ranking(
        predictions, labels.filter("user_idx = 99"), cold_only, catalog, 10
    )
    assert report["generated_users"] == 0
    assert report["missing_prediction_users"] == 1
    assert report["map_at_k"] == report["recall_at_k"] == 0.0


def test_scoring_limit_precedes_transform(model, prepared, monkeypatch):
    monkeypatch.setattr(
        model, "transform", lambda *_: pytest.fail("must not score above the limit")
    )
    with pytest.raises(ValueError, match="before cross join"):
        als.recommend_als(
            model, prepared[0]["evaluation_users"], prepared[0]["item_mapping"], 10, 1
        )


def test_model_cannot_silently_switch_to_dropping_cold_scores(model, prepared):
    model.setColdStartStrategy("drop")
    try:
        with pytest.raises(ValueError, match="nan cold-start policy"):
            als.recommend_als(
                model,
                prepared[0]["evaluation_users"],
                prepared[0]["item_mapping"],
                10,
                100,
            )
    finally:
        model.setColdStartStrategy("nan")


def test_invalid_known_scores_fail_instead_of_becoming_missing(
    model, prepared, monkeypatch
):
    monkeypatch.setattr(
        model,
        "transform",
        lambda pairs: pairs.withColumn("prediction", F.lit(float("nan"))),
    )
    with pytest.raises(ValueError, match="non-finite scores for known"):
        als.recommend_als(
            model, prepared[0]["evaluation_users"], prepared[0]["item_mapping"], 10, 100
        )


@pytest.mark.parametrize(
    "damage", ["overflow", "underflow", "duplicate", "catalog", "limit"]
)
def test_invalid_train_fails_before_spark_als(prepared, config, damage, monkeypatch):
    config = deepcopy(config)
    frames, _ = prepared
    train = frames["train_interactions"]
    if damage in {"overflow", "underflow"}:
        train = train.withColumn(
            "preference", F.lit(1e308 if damage == "overflow" else 1e-300)
        )
    elif damage == "duplicate":
        train = train.unionByName(train.limit(1))
    elif damage == "catalog":
        train = train.filter("item_idx != 2")
    else:
        config["limits"]["max_train_interactions"] = 2
    monkeypatch.setattr(
        als, "ALS", lambda **_: pytest.fail("invalid input must fail before fit")
    )
    with pytest.raises(
        ValueError, match="float-compatible|duplicate|catalog|local limit"
    ):
        als.fit_als(train, frames["item_mapping"], config)


@pytest.mark.parametrize(
    "key,value",
    [
        ("rank", 0),
        ("seed", True),
        ("alpha", float("inf")),
        ("regParam", -1),
        ("implicitPrefs", False),
        ("coldStartStrategy", "drop"),
    ],
)
def test_unsupported_configuration_is_explicit(config, key, value):
    changed = deepcopy(config)
    changed["parameters"][key] = value
    with pytest.raises(ValueError, match="ALS"):
        als.validate_als_config(changed)


@pytest.mark.parametrize("scope", ["all_train_users", "evaluation_users"])
def test_complete_comparison_and_failure_receipts(
    spark, upstream, model, tmp_path, monkeypatch, scope
):
    prep = prepare_training_data.run_stage(
        spark,
        SimpleNamespace(
            input=str(upstream[0]),
            input_manifest=str(upstream[1]),
            output=str(tmp_path / "prepared"),
            config="configs/evaluation_protocol.yaml",
            run_id="synthetic",
            attempt_id="01",
            code_sha="a" * 40,
        ),
    )
    args = SimpleNamespace(
        input=prep["output_uri"],
        input_manifest=str(Path(prep["output_uri"]) / "manifest.json"),
        output=str(tmp_path / "comparison"),
        config="configs/als.yaml",
        run_id="synthetic",
        attempt_id="01",
        code_sha="b" * 40,
    )
    # Use one fixed fitted model for both scopes. Eval-only must retain all
    # three factor users, but may score 2x3 pairs under a cap that rejects 3x3.
    requested = 2 if scope == "evaluation_users" else 3
    if scope == "evaluation_users":
        settings = als.load_als_config("configs/als_eval_only.yaml")
        settings["limits"]["max_scoring_pairs"] = 6
        config_path = tmp_path / "eval-only.yaml"
        config_path.write_text(yaml.safe_dump(settings))
        args.config = str(config_path)
    monkeypatch.setattr(run_als, "fit_als", lambda *_: model)
    manifest = run_als.run_stage(spark, args)
    run_als.validate_als_manifest(manifest)
    assert manifest["generation_scope"] == scope
    assert manifest["counts"]["train_users"] == 3
    assert manifest["counts"]["requested_users"] == requested
    assert ALSModel.load(manifest["model"]["uri"]).userFactors.count() == 3
    for name in ("als_predictions", "popularity_predictions"):
        generated = spark.read.parquet(manifest["outputs"][name]["uri"]).select(
            "user_idx"
        )
        assert generated.count() == requested
        if scope == "evaluation_users":
            frozen = spark.read.parquet(prep["outputs"]["evaluation_users"]["uri"])
            assert not generated.exceptAll(frozen).take(1)
            assert not frozen.exceptAll(generated).take(1)
    damaged_scope = deepcopy(manifest)
    damaged_scope["generation_scope"] = (
        "evaluation_users" if scope == "all_train_users" else "all_train_users"
    )
    with pytest.raises(ValueError, match="generation scope"):
        run_als.validate_als_manifest(damaged_scope)
    historical = deepcopy(manifest)
    del historical["generation_scope"]
    if scope == "all_train_users":
        run_als.validate_als_manifest(historical)
    else:
        with pytest.raises(ValueError, match="generation scope"):
            run_als.validate_als_manifest(historical)
    assert manifest["scoring"]["strategy"] == "blockwise_exact"
    damaged_scoring = deepcopy(manifest)
    damaged_scoring["scoring"]["max_block_pairs"] += 1
    with pytest.raises(ValueError, match="scoring blocks"):
        run_als.validate_als_manifest(damaged_scoring)
    reports = read_json(manifest["metrics"]["uri"])
    expected_popularity = json.loads(
        Path("tests/fixtures/popularity_expected.json").read_text()
    )["report"]
    expected_popularity["generated_users"] = requested
    assert reports["popularity"] == pytest.approx(expected_popularity)
    assert (
        reports["als"]["evaluation_users"]
        == reports["popularity"]["evaluation_users"]
        == 2
    )
    assert manifest["counts"]["scored_pairs"] == requested * 3
    # Primary quality metrics and coverage use frozen evaluation users, even
    # when extra non-evaluation users receive predictions in the legacy path.
    frozen_users = spark.read.parquet(prep["outputs"]["evaluation_users"]["uri"])
    catalog = spark.read.parquet(prep["outputs"]["item_mapping"]["uri"])
    reference, _ = als.recommend_als(model, frozen_users, catalog, 10, 6)
    _, reference_report = evaluate_ranking(
        reference,
        spark.read.parquet(prep["outputs"]["development_labels"]["uri"]),
        frozen_users,
        catalog,
        10,
    )
    for key in ("map_at_k", "recall_at_k", "catalog_coverage_at_k"):
        assert reports["als"][key] == pytest.approx(reference_report[key])
    assert manifest["parameters"]["implicitPrefs"] is True
    receipt = Path(manifest["output_uri"]) / "manifest.json"
    before = receipt.read_bytes()
    with pytest.raises(FileExistsError):
        run_als.run_stage(spark, args)
    assert receipt.read_bytes() == before
    metadata = next(
        Path(ref["uri"])
        for ref in manifest["model"]["files"]
        if "/metadata/part-" in ref["uri"]
    )
    metadata.write_bytes(metadata.read_bytes() + b" ")
    with pytest.raises(ValueError, match="model inventory/checksums"):
        run_als.validate_als_manifest(manifest)

    # Reuse the already fitted test model to isolate publication failure from fitting.
    monkeypatch.setattr(run_als, "fit_als", lambda *_: model)

    def fail_readback(*_):
        raise ValueError("injected model read-back failure")

    monkeypatch.setattr(run_als, "validate_model_readback", fail_readback)
    retry = deepcopy(args)
    retry.attempt_id = "02"
    with pytest.raises(ValueError, match="model read-back failure"):
        run_als.run_stage(spark, retry)
    assert not list(Path(args.output).rglob("attempt_id=02/manifest.json"))


def test_cli_and_metadata_limits_prevent_unapproved_work(tmp_path, monkeypatch, spark):
    monkeypatch.setattr(
        run_als,
        "create_stage_spark",
        lambda *_: pytest.fail("must reject access before Spark"),
    )
    args = [
        "--input",
        "gs://unapproved/prepared",
        "--input-manifest",
        "manifest.json",
        "--output",
        "artifacts",
        "--config",
        "configs/als.yaml",
        "--run-id",
        "test",
        "--attempt-id",
        "01",
        "--code-sha",
        "b" * 40,
    ]
    assert run_als.main(args) == 1
    with pytest.raises(SystemExit):
        run_als.main(args + ["--mode", "final_test"])
    args[1] = str(tmp_path / "input")
    monkeypatch.setenv("SPARK_MASTER", "yarn")
    assert run_als.main(args) == 1
    monkeypatch.delenv("SPARK_MASTER")
    config = als.load_als_config("configs/als.yaml")
    config["limits"]["max_train_interactions"] = 1
    config_path = tmp_path / "bounded.yaml"
    config_path.write_text(yaml.safe_dump(config))
    header = tmp_path / "manifest.json"
    header.write_text(
        json.dumps(
            {"counts": {"train_interactions": 6, "train_users": 3, "train_items": 3}}
        )
    )
    monkeypatch.setattr(
        run_als,
        "preparation_input",
        lambda *_: pytest.fail("must reject limit before upstream byte reads"),
    )
    with pytest.raises(ValueError, match="exceeds ALS local limits"):
        run_als.run_stage(
            spark,
            SimpleNamespace(
                input=str(tmp_path / "input"),
                input_manifest=str(header),
                output=str(tmp_path / "output"),
                config=str(config_path),
                run_id="synthetic",
                attempt_id="01",
                code_sha="b" * 40,
            ),
        )
