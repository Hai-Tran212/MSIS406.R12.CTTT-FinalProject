"""Prove the Spark preparation agrees with the independent M02 examples.

Intuition: the same temporal agreement must survive distributed joins and disk
I/O. A receipt is valid only when every output matches and final files stay shut.
Schema: synthetic fixture events become typed, date-partitioned Silver Parquet;
the upstream manifest below is a test stand-in, not an M1 real-data acceptance.
"""

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

from pyspark.sql import functions as F
from pyspark.sql.readwriter import DataFrameReader
import pytest

from models import prepare_training_data as stage
from models.preparation import prepare_development, validate_readback


CONFIG = Path("configs/evaluation_protocol.yaml")
EXPECTED = Path("tests/fixtures/silver_ml_expected.json")


def rows(frame):
    return sorted(
        [row.asDict(recursive=True) for row in frame.collect()],
        key=lambda row: json.dumps(row, sort_keys=True),
    )


def assert_expected(frames, counts):
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))["development"]
    names = {
        "train_interactions": "train_interactions",
        "user_mapping": "user_map",
        "item_mapping": "item_map",
        "development_labels": "labels",
    }
    for name, key in names.items():
        assert rows(frames[name]) == sorted(
            expected[key], key=lambda row: json.dumps(row, sort_keys=True)
        )
    assert [
        row.user_idx for row in frames["evaluation_users"].orderBy("user_idx").collect()
    ] == expected["evaluation_users"]
    for key, value in expected["counts"].items():
        assert counts[key] == value


def test_spark_artifacts_match_independent_m02_expected(prepared):
    frames, counts = prepared
    assert_expected(frames, counts)
    assert counts["input_silver_events"] == 27
    assert counts["train_events"] == counts["development_holdout_events"] == 10


def test_shuffle_and_future_views_do_not_change_train_knowledge(
    events, context, prepared
):
    protocol, _ = context
    changed = events.repartition(3).withColumn(
        "product_id",
        F.when(
            (
                F.col("event_time")
                >= F.to_timestamp(
                    F.lit(protocol["windows"]["development_train"]["end"])
                )
            )
            & (F.col("event_type") == "view"),
            F.lit(9999999999),
        ).otherwise(F.col("product_id")),
    )
    with prepare_development(changed, *context) as (frames, counts):
        assert_expected(frames, counts)
        assert rows(frames["train_interactions"]) == rows(
            prepared[0]["train_interactions"]
        )


@pytest.mark.parametrize("invalid", ["schema", "values", "duplicate"])
def test_invalid_silver_is_rejected(events, context, invalid):
    if invalid == "schema":
        broken = events.withColumn("price", F.col("price").cast("string"))
    elif invalid == "values":
        broken = events.withColumn("price", F.lit(float("nan")))
    else:
        broken = events.unionByName(events.limit(1))
    with pytest.raises(ValueError, match="Silver"):
        with prepare_development(broken, *context):
            pytest.fail("invalid input must not yield artifacts")


def test_aggregate_overflow_fails_before_mapping(events, context):
    protocol, contract = deepcopy(context)
    protocol["event_weights"].update(view=1e308, cart=1e308)
    with pytest.raises(ValueError, match="invalid aggregated preference count=1"):
        with prepare_development(events, protocol, contract):
            pytest.fail("overflow must not be silently removed")


def test_no_eligible_development_users_is_explicit(events, context):
    train_only = events.filter(
        F.col("event_time") < F.to_timestamp(F.lit("2019-11-01T00:00:00Z"))
    )
    with pytest.raises(ValueError, match="no eligible evaluation users"):
        with prepare_development(train_only, *context):
            pytest.fail(
                "an empty population cannot support this development experiment"
            )


def test_readiness_reports_empty_evaluation_without_enabling_training(events, context):
    train_only = events.filter(
        F.col("event_time") < F.to_timestamp(F.lit("2019-11-01T00:00:00Z"))
    )
    with prepare_development(train_only, *context, require_evaluation_users=False) as (
        frames,
        counts,
    ):
        assert counts["train_interactions"] == 6
        assert counts["train_users"] == 3
        assert counts["evaluation_users"] == counts["raw_label_users"] == 0
        assert counts["development_holdout_events"] == counts["purchase_events"] == 0
        assert frames["development_labels"].count() == 0


def args_for(upstream, output):
    silver, manifest = upstream
    return SimpleNamespace(
        input=str(silver),
        input_manifest=str(manifest),
        output=str(output),
        config=CONFIG,
        run_id="development",
        attempt_id="01",
        code_sha="a" * 40,
    )


def test_roundtrip_manifest_retry_and_final_partition_isolation(
    spark, upstream, tmp_path, monkeypatch
):
    original_reference = stage.file_reference
    checked = []

    def development_reference(uri):
        path = Path(uri)
        if path.parent.name.startswith("event_date="):
            assert (
                path.parent.name < "event_date=2019-11-15"
            ), "must not hash sealed partitions"
        checked.append(path)
        return original_reference(uri)

    monkeypatch.setattr(stage, "file_reference", development_reference)
    original_read = DataFrameReader.parquet
    input_root = upstream[0].resolve()

    def development_read(reader, *paths, **options):
        for uri in paths:
            path = Path(uri).resolve()
            if path.is_relative_to(input_root):
                assert path != input_root, "must select files before Spark reads"
                assert path.parent.name < "event_date=2019-11-15"
        return original_read(reader, *paths, **options)

    monkeypatch.setattr(DataFrameReader, "parquet", development_read)
    args = args_for(upstream, tmp_path / "ml")
    manifest = stage.run_stage(spark, args)
    assert manifest["final_test_data_read"] is False
    assert manifest["counts"]["input_silver_events"] == 20
    assert manifest["k_effective"] == 3
    assert checked
    frames = {
        name: spark.read.parquet(item["uri"])
        for name, item in manifest["outputs"].items()
    }
    assert_expected(frames, manifest["counts"])
    stage.validate_preparation_manifest(manifest)
    path = Path(manifest["output_uri"]) / "manifest.json"
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        stage.run_stage(spark, args)
    assert path.read_bytes() == before
    changed = deepcopy(manifest)
    changed["mode"] = "final_test"
    with pytest.raises(ValueError, match="development"):
        stage.validate_preparation_manifest(changed)
    # An extra part changes what a downstream Parquet reader would consume.
    extra = Path(manifest["outputs"]["train_interactions"]["uri"]) / "extra.parquet"
    extra.write_bytes(b"unrecorded part")
    with pytest.raises(ValueError, match="inventory differs"):
        stage.validate_preparation_manifest(manifest)
    extra.unlink()
    data = Path(manifest["output_checksums"][0]["uri"])
    data.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum/size mismatch"):
        stage.validate_preparation_manifest(manifest)


@pytest.mark.parametrize("damage", ["checksum", "inventory"])
def test_bad_upstream_fails_before_output_creation(spark, upstream, tmp_path, damage):
    source = json.loads(upstream[1].read_text(encoding="utf-8"))
    if damage == "checksum":
        source["output_checksums"][0]["sha256"] = "0" * 64
    else:
        source["output_checksums"].pop(0)
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    args = args_for((upstream[0], path), tmp_path / "ml")
    with pytest.raises(ValueError, match="checksum/size|upstream manifest"):
        stage.run_stage(spark, args)
    assert not list(tmp_path.rglob("run_id=*"))


def test_readback_failure_never_publishes_completed_manifest(
    spark, upstream, tmp_path, monkeypatch
):
    def fail_readback(*_):
        raise ValueError("injected read-back failure")

    monkeypatch.setattr(stage, "validate_readback", fail_readback)
    args = args_for(upstream, tmp_path / "ml")
    with pytest.raises(ValueError, match="read-back failure"):
        stage.run_stage(spark, args)
    assert not list((tmp_path / "ml").rglob("manifest.json"))


def test_same_count_wrong_values_fail_readback(prepared):
    frames, counts = prepared
    broken = dict(frames)
    broken["train_interactions"] = frames["train_interactions"].withColumn(
        "preference", F.col("preference") + 1
    )
    with pytest.raises(ValueError, match="values differ"):
        validate_readback(broken, frames, counts)


def test_cli_rejects_cloud_and_final_mode_before_spark(monkeypatch):
    def forbidden(*_):
        pytest.fail("unsupported access must fail before Spark starts")

    monkeypatch.setattr(stage, "create_stage_spark", forbidden)
    args = [
        "--input",
        "gs://not-approved/silver",
        "--input-manifest",
        "manifest.json",
        "--output",
        "artifacts",
        "--config",
        str(CONFIG),
        "--run-id",
        "test",
        "--attempt-id",
        "01",
        "--code-sha",
        "a" * 40,
    ]
    assert stage.main(args) == 1
    with pytest.raises(SystemExit) as exc:
        stage.main(args + ["--mode", "final_test"])
    assert exc.value.code == 2
