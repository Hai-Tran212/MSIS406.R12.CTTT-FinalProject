"""Check the opt-in raw cohort without changing ETL/ML sample semantics."""

from collections import Counter
import csv
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from common.spark import create_local_spark
from common.storage import file_reference, read_json
from ingestion import build_samples as samples
from ingestion.profile_input import RAW_COLUMNS


@pytest.fixture(scope="module")
def spark():
    session = create_local_spark("development-cohort-fixture")
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(RAW_COLUMNS)
        writer.writerows(rows)


def test_cohort_cli_keeps_full_history_raw_fields_and_stable_user_hash(
    spark, tmp_path, monkeypatch
):
    # Share the module Spark session while exercising the real CLI/I/O logic.
    monkeypatch.setattr(samples, "create_stage_spark", lambda _: spark)
    monkeypatch.setattr(spark, "stop", lambda: None)
    days = ["09-30", "10-01", "10-15", "10-31", "11-01", "11-14", "11-15"]
    rows = [
        [
            f"2019-{day} 00:00:00 UTC",
            "purchase" if day == "11-01" else "view",
            "1",
            "2",
            "",
            ' ACME, "Shop"\nLine ',
            "not-a-price" if day == "10-15" else "10",
            f" +{user:05d} " if day == "10-15" else str(user),
            " raw session ",
        ]
        for day in days
        for user in range(1, 21)
    ]
    paths = [tmp_path / "oct.csv", tmp_path / "nov.csv"]
    for path, months in zip(paths, ({"09", "10"}, {"11"})):
        write_csv(path, [row for row in rows if row[0][5:7] in months])
    before = [file_reference(path.as_posix()) for path in paths]
    settings = {
        "shared_config": "configs/project.yaml",
        "etl": {"max_records_per_file": 1},
        "cohort": {
            "study_start": "2019-10-01",
            "study_end_exclusive": "2019-11-15",
            "modulo": 2,
            "selected_buckets": [0],
        },
    }
    config = tmp_path / "sampling.yaml"
    config.write_text(yaml.safe_dump(settings), encoding="utf-8")
    outputs = []
    for attempt, inputs in (("01", paths), ("02", list(reversed(paths)))):
        assert (
            samples.main(
                [
                    "--mode",
                    "cohort",
                    "--input",
                    *[path.as_posix() for path in inputs],
                    "--output",
                    (tmp_path / "out").as_posix(),
                    "--config",
                    config.as_posix(),
                    "--run-id",
                    "cohort",
                    "--attempt-id",
                    attempt,
                ]
            )
            == 0
        )
        root = (
            tmp_path
            / f"out/run_id=cohort/stage=development_cohort/attempt_id={attempt}"
        )
        manifest = read_json((root / "manifest.json").as_posix())
        assert manifest["status"] == "completed"
        actual = []
        for ref in manifest["output_checksums"]:
            assert file_reference(ref["uri"]) == ref
            with Path(ref["uri"]).open(encoding="utf-8", newline="") as source:
                reader = csv.reader(source, strict=True)
                assert next(reader) == RAW_COLUMNS
                actual.extend(tuple(row) for row in reader)
        users = {int(row[7]) for row in actual}
        assert 0 < len(users) < 20
        expected = [
            tuple(row)
            for row in rows
            if int(row[7]) in users and "2019-10-01" <= row[0][:10] < "2019-11-15"
        ]
        assert Counter(actual) == Counter(expected)
        assert manifest["counts"] == {
            "sample_events": 5 * len(users),
            "sample_users": len(users),
        }
        assert set(manifest["coverage"]["dates_utc"]) == {
            "2019-10-01",
            "2019-10-15",
            "2019-10-31",
            "2019-11-01",
            "2019-11-14",
        }
        assert manifest["config"] == file_reference(config.as_posix())
        outputs.append(Counter(actual))
    assert outputs[0] == outputs[1]
    assert before == [file_reference(path.as_posix()) for path in paths]
    # Retrying an existing attempt must not overwrite its completed manifest.
    assert (
        samples.main(
            [
                "--mode",
                "cohort",
                "--input",
                paths[0].as_posix(),
                "--output",
                (tmp_path / "out").as_posix(),
                "--config",
                config.as_posix(),
                "--run-id",
                "cohort",
                "--attempt-id",
                "01",
            ]
        )
        == 1
    )


def test_empty_cohort_does_not_publish_completed_manifest(spark, tmp_path, monkeypatch):
    monkeypatch.setattr(samples, "create_stage_spark", lambda _: spark)
    monkeypatch.setattr(spark, "stop", lambda: None)
    path = tmp_path / "outside.csv"
    write_csv(
        path, [["2019-11-15 00:00:00 UTC", "view", "1", "2", "", "", "1", "3", ""]]
    )
    config = tmp_path / "sampling.yaml"
    config.write_text(
        yaml.safe_dump(
            {
                "shared_config": "configs/project.yaml",
                "cohort": {
                    "study_start": "2019-10-01",
                    "study_end_exclusive": "2019-11-15",
                    "modulo": 1,
                    "selected_buckets": [0],
                },
            }
        ),
        encoding="utf-8",
    )
    assert (
        samples.main(
            [
                "--mode",
                "cohort",
                "--input",
                path.as_posix(),
                "--output",
                (tmp_path / "out").as_posix(),
                "--config",
                config.as_posix(),
                "--run-id",
                "empty",
                "--attempt-id",
                "01",
            ]
        )
        == 1
    )
    assert not list((tmp_path / "out").rglob("manifest.json"))


@pytest.mark.parametrize("change", ["width", "timestamp", "user_id", "overflow"])
def test_unassignable_selection_keys_fail_instead_of_losing_history(tmp_path, change):
    row = ["2019-10-01 00:00:00 UTC", "view", "1", "2", "", "", "10", "7", ""]
    if change == "width":
        row.pop()
    elif change == "timestamp":
        row[0] = "bad-time"
    elif change == "user_id":
        row[7] = "7.5"
    else:
        row[7] = "9223372036854775808"
    path = tmp_path / "bad.csv"
    write_csv(path, [row])
    with pytest.raises(ValueError):
        list(
            samples.cohort_records(
                [path.as_posix()], datetime(2019, 10, 1), datetime(2019, 11, 15)
            )
        )


def test_existing_etl_mode_keeps_prefix_limit_and_ignores_cohort_config(tmp_path):
    paths = []
    for month in (10, 11):
        path = tmp_path / f"{month}.csv"
        write_csv(
            path,
            [
                [f"2019-{month}-01 00:00:00 UTC", event, "1", "2", "", "", "1", "3", ""]
                for event in ("view", "cart", "purchase", "view")
            ],
        )
        paths.append(path.as_posix())
    config = tmp_path / "sampling.yaml"
    config.write_text(
        yaml.safe_dump(
            {
                "shared_config": "configs/project.yaml",
                "etl": {"max_records_per_file": 3},
                "cohort": {"not_used_by_etl": True},
            }
        ),
        encoding="utf-8",
    )
    assert (
        samples.main(
            [
                "--mode",
                "etl",
                "--input",
                *paths,
                "--output",
                (tmp_path / "out").as_posix(),
                "--config",
                config.as_posix(),
                "--run-id",
                "etl",
                "--attempt-id",
                "01",
            ]
        )
        == 0
    )
    manifest = read_json(
        (
            tmp_path / "out/run_id=etl/stage=etl_sample/attempt_id=01/manifest.json"
        ).as_posix()
    )
    assert manifest["counts"]["sample_events"] == 6
