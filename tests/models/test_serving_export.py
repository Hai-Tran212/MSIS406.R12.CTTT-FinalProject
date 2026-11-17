"""Prove the raw-ID handoff independently of ALS's floating-point fit results.

Intuition: M3 must get the same users, products, scores and ranks that M2 intended.
Hand-authored expected JSON makes the translation reviewable without training.
Schema: explicit long/int/double Spark types preserve fixture IDs beyond 2^53.
Pipeline: fixture -> export -> consumer validation -> Parquet round-trip; a
separate integration test follows the real synthetic preparation/ALS receipts.
"""

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

from pyspark.sql import functions as F
from pyspark.sql.readwriter import DataFrameReader
import pytest

from common.storage import read_json
from models import export_serving, prepare_training_data, run_als
from models.development_io import validate_outputs
from models.serving_export import (
    build_serving_tables,
    load_export_config,
    validate_serving_tables,
)


FIXTURE = Path("tests/fixtures/serving_export_fixture.json")
EXPECTED = Path("tests/fixtures/serving_export_expected.json")
PREDICTIONS = "user_idx int, recommendations array<struct<item_idx:int,score:double>>"
RAW = (
    "model_version string, k_requested int, k_effective int, "
    "recommendations array<struct<product_id:long,rank:int,score:double>>"
)


@pytest.fixture(scope="module")
def example(spark):
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert data["scope"] == "synthetic_only"
    frames = {
        "als_predictions": spark.createDataFrame(data["als_predictions"], PREDICTIONS),
        "popularity_predictions": spark.createDataFrame(
            data["popularity_predictions"], PREDICTIONS
        ),
        "user_mapping": spark.createDataFrame(
            data["user_mapping"], "user_idx int, user_id long"
        ),
        "item_mapping": spark.createDataFrame(
            data["item_mapping"], "item_idx int, product_id long"
        ),
    }
    return data, frames


def build(frames, k=2):
    return build_serving_tables(
        frames["als_predictions"],
        frames["popularity_predictions"],
        frames["user_mapping"],
        frames["item_mapping"],
        k,
        "fixture-v1",
    )


@pytest.fixture(scope="module")
def exported(example):
    frames = {name: frame.persist() for name, frame in build(example[1]).items()}
    yield frames
    for frame in frames.values():
        frame.unpersist()


def raw_tables(spark, rows):
    return {
        "top_k_serving": spark.createDataFrame(
            rows["top_k_serving"], "user_id long, " + RAW
        ),
        "popularity_fallback": spark.createDataFrame(rows["popularity_fallback"], RAW),
    }


def test_hand_authored_ids_scores_and_ranks_survive_disk(spark, exported, tmp_path):
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    for name, frame in exported.items():
        key = "user_id" if name == "top_k_serving" else "model_version"
        assert [
            row.asDict(recursive=True) for row in frame.orderBy(key).collect()
        ] == expected[name]
        frame.write.parquet((tmp_path / name).as_posix())
    validate_outputs(spark, tmp_path, exported)
    restored = {
        name: spark.read.parquet((tmp_path / name).as_posix()) for name in exported
    }
    assert validate_serving_tables(restored, "fixture-v1", 2, 3) == {
        "served_users": 3,
        "fallback_versions": 1,
    }
    ids = [
        row.user_id for row in restored["top_k_serving"].orderBy("user_id").collect()
    ]
    assert ids == [9007199254740993, 9007199254740995, 9007199254740997]


def test_m3_can_validate_expected_without_index_mappings(spark):
    tables = raw_tables(spark, json.loads(EXPECTED.read_text(encoding="utf-8")))
    assert validate_serving_tables(tables, "fixture-v1", 2, 3)["served_users"] == 3


def test_k_larger_than_catalog_and_partition_order(example):
    frames = {name: frame.repartition(2) for name, frame in example[1].items()}
    for name in ("als_predictions", "popularity_predictions"):
        used = F.transform("recommendations", lambda entry: entry.item_idx)
        remaining = F.element_at(
            F.array_except(F.array(F.lit(0), F.lit(1), F.lit(2)), used), 1
        )
        frames[name] = frames[name].withColumn(
            "recommendations",
            F.concat(
                "recommendations",
                F.array(
                    F.struct(remaining.alias("item_idx"), F.lit(-2.0).alias("score"))
                ),
            ),
        )
    tables = build(frames, k=10)
    assert validate_serving_tables(tables, "fixture-v1", 10, 3)["served_users"] == 3
    assert (
        tables["top_k_serving"].filter("k_requested = 10 AND k_effective = 3").count()
        == 3
    )


@pytest.mark.parametrize(
    "damage",
    [
        "missing_user",
        "missing_prediction",
        "short_primary",
        "duplicate_index",
        "duplicate_raw_user",
        "missing_product",
        "different_fallback",
    ],
)
def test_lossy_or_inconsistent_inputs_fail_before_export(example, damage):
    frames = dict(example[1])
    if damage == "missing_user":
        frames["user_mapping"] = frames["user_mapping"].filter("user_idx != 2")
    elif damage == "missing_prediction":
        frames["als_predictions"] = frames["als_predictions"].filter("user_idx != 2")
    elif damage == "short_primary":
        frames["als_predictions"] = frames["als_predictions"].withColumn(
            "recommendations", F.slice("recommendations", 1, 1)
        )
    elif damage == "duplicate_index":
        frames["user_mapping"] = frames["user_mapping"].unionByName(
            frames["user_mapping"].limit(1)
        )
    elif damage == "duplicate_raw_user":
        frames["user_mapping"] = frames["user_mapping"].withColumn(
            "user_id", F.lit(9007199254740993)
        )
    elif damage == "missing_product":
        frames["item_mapping"] = frames["item_mapping"].filter("item_idx != 2")
    else:
        frames["popularity_predictions"] = frames["popularity_predictions"].withColumn(
            "recommendations",
            F.when(
                F.col("user_idx") == 2,
                F.array(
                    F.struct(F.lit(0).alias("item_idx"), F.lit(10.0).alias("score")),
                    F.struct(F.lit(1).alias("item_idx"), F.lit(9.0).alias("score")),
                ),
            ).otherwise(F.col("recommendations")),
        )
    with pytest.raises(
        ValueError, match="all train users|incomplete|duplicate|candidate|identical"
    ):
        build(frames)


@pytest.mark.parametrize(
    "damage",
    [
        "version",
        "rank_gap",
        "duplicate_item",
        "nan",
        "null_score",
        "bad_order",
        "tie_order",
        "short",
        "empty_fallback",
    ],
)
def test_raw_consumer_rejects_invalid_bundles(spark, damage):
    rows = json.loads(EXPECTED.read_text(encoding="utf-8"))
    recommendations = rows["top_k_serving"][0]["recommendations"]
    if damage == "version":
        rows["popularity_fallback"][0]["model_version"] = "another-model"
    elif damage == "rank_gap":
        recommendations[1]["rank"] = 3
    elif damage == "duplicate_item":
        recommendations[1]["product_id"] = recommendations[0]["product_id"]
    elif damage in {"nan", "null_score"}:
        recommendations[0]["score"] = float("nan") if damage == "nan" else None
    elif damage == "bad_order":
        recommendations[1]["score"] = 4.0
    elif damage == "tie_order":
        tied = rows["top_k_serving"][2]["recommendations"]
        tied[0]["product_id"], tied[1]["product_id"] = (
            tied[1]["product_id"],
            tied[0]["product_id"],
        )
    elif damage == "short":
        recommendations.pop()
    else:
        rows["popularity_fallback"] = []
    with pytest.raises(ValueError, match="invalid|order|exactly one"):
        validate_serving_tables(raw_tables(spark, rows), "fixture-v1", 2, 3)


@pytest.fixture(scope="module")
def comparison(spark, upstream, tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic-export-chain")
    prepared = prepare_training_data.run_stage(
        spark,
        SimpleNamespace(
            input=str(upstream[0]),
            input_manifest=str(upstream[1]),
            output=str(root / "prepared"),
            config="configs/evaluation_protocol.yaml",
            run_id="synthetic",
            attempt_id="01",
            code_sha="a" * 40,
        ),
    )
    return run_als.run_stage(
        spark,
        SimpleNamespace(
            input=prepared["output_uri"],
            input_manifest=str(Path(prepared["output_uri"]) / "manifest.json"),
            output=str(root / "comparison"),
            config="configs/als.yaml",
            run_id="synthetic",
            attempt_id="01",
            code_sha="b" * 40,
        ),
    )


def args_for(comparison, output):
    return SimpleNamespace(
        input=comparison["output_uri"],
        input_manifest=str(Path(comparison["output_uri"]) / "manifest.json"),
        output=str(output),
        config="configs/serving_export.yaml",
        run_id="synthetic",
        attempt_id="01",
        code_sha="c" * 40,
    )


def test_complete_handoff_binds_version_and_generation_population(
    spark, comparison, tmp_path, monkeypatch
):
    original = DataFrameReader.parquet
    allowed = {
        Path(comparison["outputs"][name]["uri"]).resolve()
        for name in ("als_predictions", "popularity_predictions")
    }
    prepared = read_json(comparison["input_manifests"][0]["uri"])
    allowed |= {
        Path(prepared["outputs"][name]["uri"]).resolve()
        for name in ("user_mapping", "item_mapping")
    }
    export_root = tmp_path / "export"

    def predictions_and_mappings_only(reader, *paths, **options):
        assert all(
            Path(path).resolve() in allowed
            or Path(path).resolve().is_relative_to(export_root)
            for path in paths
        )
        return original(reader, *paths, **options)

    monkeypatch.setattr(DataFrameReader, "parquet", predictions_and_mappings_only)
    args = args_for(comparison, export_root)
    manifest = export_serving.run_stage(spark, args)
    export_serving.validate_serving_manifest(manifest)
    # M3 validates only the delivered bundle; producer training inputs can be absent.
    with monkeypatch.context() as consumer:
        consumer.setattr(
            export_serving,
            "comparison_input",
            lambda *_: pytest.fail("consumer must not open training provenance"),
        )
        consumer.setattr(
            export_serving,
            "read_json",
            lambda *_: pytest.fail("consumer must not open producer/config files"),
        )
        export_serving.validate_serving_manifest(manifest)
    wrong_identity = deepcopy(manifest)
    wrong_identity["input_manifests"][0]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="input/config checksum"):
        export_serving.verify_export_provenance(wrong_identity)
    assert (
        manifest["counts"]["generation_users"]
        == manifest["counts"]["served_users"]
        == 3
    )
    assert comparison["counts"]["evaluation_users"] == 2
    assert manifest["consumer_acceptance"] == "pending"
    tables = {
        name: spark.read.parquet(output["uri"])
        for name, output in manifest["outputs"].items()
    }
    assert (
        validate_serving_tables(tables, manifest["model_version"], 10, 3)[
            "fallback_versions"
        ]
        == 1
    )
    receipt = Path(manifest["output_uri"]) / "manifest.json"
    before = receipt.read_bytes()
    with pytest.raises(FileExistsError):
        export_serving.run_stage(spark, args)
    assert receipt.read_bytes() == before
    changed = deepcopy(manifest)
    changed["model_version"] = "mislabelled-version"
    with pytest.raises(ValueError, match="not bound"):
        export_serving.validate_serving_manifest(changed)
    data = Path(manifest["output_checksums"][0]["uri"])
    data.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="inventory/checksums"):
        export_serving.validate_serving_manifest(manifest)


def test_readback_failure_never_publishes_a_handoff(
    spark, comparison, tmp_path, monkeypatch
):
    def fail_readback(*_):
        raise ValueError("injected export read-back failure")

    monkeypatch.setattr(export_serving, "validate_outputs", fail_readback)
    with pytest.raises(ValueError, match="read-back failure"):
        export_serving.run_stage(spark, args_for(comparison, tmp_path))
    assert not list(tmp_path.rglob("manifest.json"))


def test_bundle_version_changes_with_each_frozen_identity():
    source, config = {"sha256": "a" * 64}, {"sha256": "b" * 64}
    version = export_serving.export_version(source, config, "c" * 40)
    assert version == export_serving.export_version(source, config, "c" * 40)
    assert version != export_serving.export_version(
        {"sha256": "d" * 64}, config, "c" * 40
    )
    assert version != export_serving.export_version(
        source, {"sha256": "d" * 64}, "c" * 40
    )
    assert version != export_serving.export_version(source, config, "d" * 40)


def test_config_and_cli_reject_other_release_routes(tmp_path, monkeypatch):
    assert load_export_config("configs/serving_export.yaml")["consumer"] == "M3"
    path = tmp_path / "config.yaml"
    path.write_text("source_stage: final_test\n")
    with pytest.raises(ValueError, match="unsupported"):
        load_export_config(path)
    monkeypatch.setattr(
        export_serving,
        "create_stage_spark",
        lambda *_: pytest.fail("unsupported access must fail before Spark"),
    )
    args = [
        "--input",
        "gs://unapproved/comparison",
        "--input-manifest",
        "manifest.json",
        "--output",
        "artifacts",
        "--config",
        "configs/serving_export.yaml",
        "--run-id",
        "test",
        "--attempt-id",
        "01",
        "--code-sha",
        "c" * 40,
    ]
    assert export_serving.main(args) == 1
    with pytest.raises(SystemExit):
        export_serving.main(args + ["--activate"])
