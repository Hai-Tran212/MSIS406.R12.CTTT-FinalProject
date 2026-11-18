"""Generation is an explicit workload choice, not a change to train/eval rules."""

from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from models.als import (
    generation_scope,
    generation_user_count,
    load_als_config,
    validate_als_config,
)
from models import export_serving, run_als, run_ml


def test_eval_config_preserves_all_method_parameters():
    legacy = load_als_config("configs/als.yaml")
    evaluation = load_als_config("configs/als_eval_only.yaml")
    assert generation_scope(legacy) == "all_train_users"
    assert generation_scope(evaluation) == "evaluation_users"
    without_scope = deepcopy(evaluation)
    del without_scope["generation_scope"]
    assert without_scope == legacy
    counts = {"train_users": 410, "evaluation_users": 11}
    assert generation_user_count(legacy, counts) == 410
    assert generation_user_count(evaluation, counts) == 11


@pytest.mark.parametrize("scope", [None, "served_users", "first_10", [], True])
def test_invalid_scope_cannot_silently_select_a_subset(scope):
    settings = load_als_config("configs/als.yaml")
    settings["generation_scope"] = scope
    with pytest.raises(ValueError, match="generation_scope"):
        validate_als_config(settings)


@pytest.mark.parametrize("limit", ["train", "scoring"])
def test_eval_limits_fail_before_upstream_reads_or_fitting(
    tmp_path, monkeypatch, limit
):
    config = load_als_config("configs/als_eval_only.yaml")
    counts = {
        "train_interactions": 6,
        "train_users": 3,
        "train_items": 3,
        "evaluation_users": 2,
    }
    config["limits"] = {
        "max_train_interactions": 5 if limit == "train" else 6,
        "max_scoring_pairs": 5 if limit == "scoring" else 6,
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config))
    manifest = tmp_path / "header.json"
    manifest.write_text(json.dumps({"counts": counts}))
    monkeypatch.setattr(
        run_als,
        "preparation_input",
        lambda *_: pytest.fail("must reject before upstream reads"),
    )
    spark_stub = SimpleNamespace(sparkContext=SimpleNamespace(master="local[2]"))
    args = SimpleNamespace(
        input=str(tmp_path / "input"),
        input_manifest=str(manifest),
        output=str(tmp_path / "output"),
        config=str(path),
        run_id="fixture",
        attempt_id="01",
        code_sha="a" * 40,
    )
    with pytest.raises(ValueError, match="exceeds ALS local limits"):
        run_als.run_stage(spark_stub, args)
    assert not Path(args.output).exists()


def test_serving_orchestrator_rejects_eval_mode_before_stage_work(tmp_path):
    config = yaml.safe_load(Path("configs/ml_pipeline.yaml").read_text())
    config["als_config"] = "configs/als_eval_only.yaml"
    path = tmp_path / "pipeline.yaml"
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match="serving pipeline requires all-train"):
        run_ml.load_components(path)


def test_export_rejects_eval_mode_instead_of_claiming_all_train_users(
    tmp_path, monkeypatch
):
    path = tmp_path / "comparison.json"
    path.write_text(json.dumps({"generation_scope": "evaluation_users"}))
    monkeypatch.setattr(export_serving, "validate_als_manifest", lambda *_: None)
    with pytest.raises(ValueError, match="serving export requires all-train"):
        export_serving.comparison_input(path, tmp_path, {})
