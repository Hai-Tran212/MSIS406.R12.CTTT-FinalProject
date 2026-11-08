"""Compare actual Spark/Parquet to the independently frozen Phase 1 oracle."""

import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import random
from types import SimpleNamespace

import pytest

from common.data_contract import load_contract
from common.manifest import validate_local_files
from common.spark import create_local_spark
from common.storage import file_reference, write_json
from ingestion.build_samples import select_user_history
from processing.bronze_to_silver import classify, read_raw, run_stage, split_events
from validate_fixture import validate_result


INPUTS = [
    "tests/fixtures/bronze_fixture.csv",
    "tests/fixtures/bronze_contract_cases.csv",
]
CONFIG = Path("configs/data_contract.yaml")


@pytest.fixture(scope="module")
def spark():
    session = create_local_spark("phase2-correctness")
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()


def json_value(value):
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc).isoformat()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def fixture_actual(silver, quarantine, counts):
    rows = []
    for row in quarantine.collect():
        row = row.asDict(recursive=True)
        # Spark diagnostics supplement the oracle's structural error.
        if row["_corrupt_record"] is not None:
            assert row["error_reason"] == "malformed_csv"
        row["_corrupt_record"] = None
        row["parsed_values"] = {
            key: json_value(value) for key, value in row["parsed_values"].items()
        }
        price = row["parsed_values"]["price"]
        if price is not None and not math.isfinite(price):
            row["parsed_values"]["price"] = row["raw_fields"][6]
        rows.append(row)
    return {
        "contract_version": "1.0.0",
        "counts": counts,
        "silver": [
            {key: json_value(value) for key, value in row.asDict().items()}
            for row in silver.collect()
        ],
        "quarantine": rows,
    }


def test_fixture_parquet_manifest_and_immutable_attempt(spark, tmp_path):
    original_config = tmp_path / "original-contract.yaml"
    original_shared = tmp_path / "original-project.yaml"
    original_config.write_bytes(CONFIG.read_bytes())
    original_shared.write_bytes(Path("configs/project.yaml").read_bytes())
    args = SimpleNamespace(
        input=INPUTS,
        output=tmp_path.as_posix(),
        config=CONFIG,
        run_id="fixture",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
        config_uri=original_config.as_posix(),
        shared_config_uri=original_shared.as_posix(),
    )
    manifest = run_stage(spark, args)
    validate_local_files(manifest)
    assert manifest["config"]["uri"] == original_config.as_posix()
    assert manifest["input_sources"][-1]["uri"] == original_shared.as_posix()
    assert manifest["counts"] == {
        "etl_input_events": 40,
        "silver_events": 18,
        "duplicates_removed": 2,
        "quarantine_events": 20,
    }
    output = manifest["output_uri"]
    silver = spark.read.parquet(output + "/silver")
    quarantine = spark.read.parquet(output + "/quarantine")
    actual = fixture_actual(silver, quarantine, manifest["counts"])
    expected = json.loads(
        Path("tests/fixtures/bronze_expected.json").read_text(encoding="utf-8")
    )
    validate_result(actual, expected, load_contract(CONFIG))
    with pytest.raises(FileExistsError):
        run_stage(spark, args)


def test_distributed_config_mismatch_fails_before_attempt(spark, tmp_path):
    wrong = tmp_path / "wrong.yaml"
    wrong.write_text("different: true\n", encoding="utf-8")
    args = SimpleNamespace(
        input=INPUTS,
        output=(tmp_path / "outputs").as_posix(),
        config=CONFIG,
        run_id="config-mismatch",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
        config_uri=wrong.as_posix(),
    )
    with pytest.raises(ValueError, match="distributed config differs"):
        run_stage(spark, args)
    assert not (tmp_path / "outputs").exists()


def test_bronze_upload_manifest_is_accepted_by_real_silver(spark, tmp_path):
    source = file_reference(INPUTS[0])
    bronze = tmp_path / "bronze-manifest.json"
    write_json(
        bronze.as_posix(),
        {
            "status": "completed",
            "stage": "bronze_upload",
            "source": {**source, "generation": "7", "upload_status": "uploaded"},
        },
    )
    args = SimpleNamespace(
        input=[INPUTS[0]],
        input_manifest=bronze.as_posix(),
        output=(tmp_path / "outputs").as_posix(),
        config=CONFIG,
        run_id="bronze-handoff",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
    )
    manifest = run_stage(spark, args)
    validate_local_files(manifest)
    assert manifest["input_manifests"] == [file_reference(bronze.as_posix())]
    assert manifest["counts"]["etl_input_events"] == 20
    assert manifest["counts"]["silver_events"] > 0


@pytest.mark.parametrize("mismatch", ["checksum", "bytes", "missing_source"])
def test_input_manifest_mismatch_fails_before_spark_or_attempt(tmp_path, mismatch):
    source = file_reference(INPUTS[0])
    selection = {"status": "completed", "source": source}
    if mismatch == "checksum":
        source["sha256"] = "0" * 64
    elif mismatch == "bytes":
        source["bytes"] += 1
    else:
        selection = {
            "status": "completed",
            "output_checksums": [source, file_reference(INPUTS[1])],
        }
    path = tmp_path / "input-manifest.json"
    write_json(path.as_posix(), selection)
    args = SimpleNamespace(
        input=[INPUTS[0]],
        input_manifest=path.as_posix(),
        output=(tmp_path / "outputs").as_posix(),
        config=CONFIG,
        run_id="input-mismatch",
        attempt_id="01",
    )
    with pytest.raises(ValueError, match="input bytes differ"):
        run_stage(None, args)
    assert not (tmp_path / "outputs").exists()


def test_shuffled_snapshot_keeps_hash_sessions_and_date_partitions(spark, tmp_path):
    contract = load_contract(CONFIG)
    original, _ = split_events(classify(read_raw(spark, INPUTS), contract), contract)
    shuffled = []
    for uri in INPUTS:
        with Path(uri).open(encoding="utf-8", newline="") as handle:
            header, *records = csv.reader(handle)
        random.Random(42).shuffle(records)
        path = tmp_path / Path(uri).name
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            writer.writerows(records)
        shuffled.append(path.as_posix())
    rerun, _ = split_events(
        classify(read_raw(spark, list(reversed(shuffled))), contract), contract
    )
    assert set(map(tuple, original.collect())) == set(map(tuple, rerun.collect()))
    assert (
        original.groupBy("event_date").count().orderBy("event_date").collect()
        == rerun.groupBy("event_date").count().orderBy("event_date").collect()
    )


@pytest.mark.parametrize(
    "content",
    [
        "wrong,header\n",
        ",".join(
            [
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
        )
        + '\n"unclosed',
    ],
)
def test_bad_csv_fails_without_completed_manifest(spark, tmp_path, content):
    path = tmp_path / "bad.csv"
    path.write_text(content, encoding="utf-8")
    args = SimpleNamespace(
        input=[path.as_posix()],
        output=(tmp_path / "output").as_posix(),
        config=CONFIG,
        run_id="bad",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
    )
    with pytest.raises(Exception):
        run_stage(spark, args)
    assert not list((tmp_path / "output").rglob("manifest.json"))


def test_ml_user_hash_preserves_entire_in_window_histories(spark):
    rows = [
        (user, datetime(2019, month, 1), f"{user}-{month}-{event}")
        for user in range(1, 21)
        for month in (9, 10, 11, 12)
        for event in range(3)
    ]
    events = spark.createDataFrame(rows, ["user_id", "event_time", "event_fingerprint"])
    settings = {
        "study_start": "2019-10-01",
        "study_end_exclusive": "2019-12-01",
        "modulo": 2,
        "selected_buckets": [0],
    }
    first = select_user_history(events, settings)
    rerun = select_user_history(
        events.orderBy("event_fingerprint", ascending=False), settings
    )
    assert set(map(tuple, first.collect())) == set(map(tuple, rerun.collect()))
    assert 0 < first.select("user_id").distinct().count() < 20
    assert {row["count"] for row in first.groupBy("user_id").count().collect()} == {6}
    assert {row.event_time.month for row in first.collect()} == {10, 11}


def test_all_invalid_still_publishes_readable_empty_silver(spark, tmp_path):
    path = tmp_path / "invalid.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        from ingestion.profile_input import RAW_COLUMNS

        writer.writerow(RAW_COLUMNS)
        writer.writerow(["bad-time", "view", "1", "2", "", "", "0", "3", ""])
    args = SimpleNamespace(
        input=[path.as_posix()],
        output=(tmp_path / "output").as_posix(),
        config=CONFIG,
        run_id="all-invalid",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
    )
    manifest = run_stage(spark, args)
    validate_local_files(manifest)
    assert manifest["counts"] == {
        "etl_input_events": 1,
        "silver_events": 0,
        "duplicates_removed": 0,
        "quarantine_events": 1,
    }
