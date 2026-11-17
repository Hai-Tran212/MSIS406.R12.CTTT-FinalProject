"""Readiness distinguishes valid input from workload/label blockers.

Use the real fixture preparation; never fit a model to decide if fitting is safe.
"""

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import check_ml_readiness as readiness


def arguments(upstream, tmp_path):
    return SimpleNamespace(
        input=str(upstream[0]),
        input_manifest=str(upstream[1]),
        config="configs/evaluation_protocol.yaml",
        als_config="configs/als.yaml",
        serving_config="configs/serving.yaml",
        max_events=20000,
        output=str(tmp_path / "report.json"),
    )


def test_exact_development_files_and_mappings(spark, upstream, tmp_path):
    args = arguments(upstream, tmp_path)
    report = readiness.assess(spark, args, readiness.inspect_inputs(args))
    assert report["counts"]["input_silver_events"] == 20
    assert report["counts"]["train_interactions"] == 6
    assert report["counts"]["evaluation_users"] == 2
    assert report["scoring_pairs"] == 9
    assert report["mappings"]["user_mapping"]["rows"] == 3
    assert report["mappings"]["item_mapping"]["rows"] == 3
    assert (
        report["ready_for_current_als"] and report["ready_for_current_local_pipeline"]
    )
    assert not report["blockers"]
    assert not report["model_trained"] and not report["final_test_data_read"]
    assert not Path(args.output).exists()
    assert all(
        "event_date=2019-11-15" not in ref["uri"] for ref in report["input_sources"]
    )
    assert all(
        row["event_date"] < "2019-11-15" for row in report["development_coverage"]
    )


def test_limits_reported_without_raising_or_training(spark, upstream, tmp_path):
    args = arguments(upstream, tmp_path)
    als = yaml.safe_load(Path(args.als_config).read_text())
    als["limits"] = {"max_train_interactions": 1, "max_scoring_pairs": 8}
    als_path = tmp_path / "als.yaml"
    als_path.write_text(yaml.safe_dump(als))
    args.als_config = str(als_path)
    serving = yaml.safe_load(Path(args.serving_config).read_text())
    serving["max_served_users"] = 2
    serving_path = tmp_path / "serving.yaml"
    serving_path.write_text(yaml.safe_dump(serving))
    args.serving_config = str(serving_path)
    report = readiness.assess(spark, args, readiness.inspect_inputs(args))
    assert report["blockers"] == [
        "als_train_limit",
        "als_scoring_limit",
        "all_train_users_serving_limit",
    ]
    assert report["checks"]["eligible_evaluation_users"]
    assert not report["ready_for_current_als"] and not report["model_trained"]


def test_eval_only_readiness_uses_full_frozen_population(spark, upstream, tmp_path):
    args = arguments(upstream, tmp_path)
    settings = yaml.safe_load(Path("configs/als_eval_only.yaml").read_text())
    settings["limits"]["max_scoring_pairs"] = 6  # Legacy 3x3 would fail.
    config_path = tmp_path / "eval-only.yaml"
    config_path.write_text(yaml.safe_dump(settings))
    args.als_config = str(config_path)
    report = readiness.assess(spark, args, readiness.inspect_inputs(args))
    assert report["generation_scope"] == "evaluation_users"
    assert report["generation_users"] == report["counts"]["evaluation_users"] == 2
    assert report["counts"]["train_users"] == 3
    assert report["scoring_pairs"] == 6 and report["all_train_scoring_pairs"] == 9
    assert report["ready_for_current_als"]
    assert not report["ready_for_current_local_pipeline"]
    assert report["coverage_user_scope"] == "evaluation_users"
    settings["limits"]["max_scoring_pairs"] = 5
    config_path.write_text(yaml.safe_dump(settings))
    blocked = readiness.assess(spark, args, readiness.inspect_inputs(args))
    assert not blocked["checks"]["als_scoring_limit"]
    assert not blocked["ready_for_current_als"]


def test_declared_bound_fails_before_file_selection(upstream, tmp_path, monkeypatch):
    args = arguments(upstream, tmp_path)
    args.max_events = 26  # Upstream includes 27 rows; only 20 are development.
    monkeypatch.setattr(
        readiness, "development_inputs", lambda *_: pytest.fail("oversized input")
    )
    with pytest.raises(ValueError, match="event bound"):
        readiness.inspect_inputs(args)


def test_protocol_mismatch_fails_before_selection(upstream, tmp_path, monkeypatch):
    args = arguments(upstream, tmp_path)
    settings = yaml.safe_load(Path(args.als_config).read_text())
    other = tmp_path / "other-protocol.yaml"
    other.write_bytes(Path(args.config).read_bytes())
    settings["evaluation_protocol"] = str(other)
    path = tmp_path / "als.yaml"
    path.write_text(yaml.safe_dump(settings))
    args.als_config = str(path)
    monkeypatch.setattr(
        readiness, "development_inputs", lambda *_: pytest.fail("mismatched protocol")
    )
    with pytest.raises(ValueError, match="same protocol"):
        readiness.inspect_inputs(args)


def test_cli_preserves_existing_report_before_spark(tmp_path, monkeypatch):
    report = tmp_path / "report.json"
    report.write_text("unchanged")
    monkeypatch.setattr(
        readiness, "create_local_spark", lambda _: pytest.fail("existing report")
    )
    assert (
        readiness.main(
            [
                "--input",
                "unused",
                "--input-manifest",
                "unused.json",
                "--output",
                str(report),
            ]
        )
        == 1
    )
    assert report.read_text() == "unchanged"


def test_cli_rejects_remote_input_before_spark(tmp_path, monkeypatch):
    monkeypatch.setattr(
        readiness, "create_local_spark", lambda _: pytest.fail("remote input")
    )
    assert (
        readiness.main(
            [
                "--input",
                "gs://unapproved/silver",
                "--input-manifest",
                "unused.json",
                "--output",
                str(tmp_path / "report.json"),
            ]
        )
        == 1
    )
