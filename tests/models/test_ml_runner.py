"""Test the runner/ML boundary, not a second implementation of recommendation logic.

Intuition: independent module tests cannot prove that subprocess flags, receipt
namespaces, validators and retry identities line up. Exercise the real Silver
and ML commands through M1's runner, while labeling analytics as a placeholder.
Schema: twenty synthetic raw events cover M02's development train and holdout.
Pipeline: fail ML under a deliberately tiny bound -> fix it -> reuse Silver and
analytics while running real ML -> reuse the accepted ML receipt without refit.
"""

from copy import deepcopy
import os
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest
import yaml

from common.manifest import validate_stage_metadata
from common.storage import attempt_path, file_reference, read_json
from models import run_ml
from models.export_serving import validate_serving_manifest
import run_pipeline as runner


def test_default_definition_covers_the_complete_config_graph():
    settings, _, files = run_ml.load_components("configs/ml_pipeline.yaml")
    definition = yaml.safe_load(Path("configs/pipeline_ml_local.yaml").read_text())
    stage = definition["stages"]["ml"]
    assert settings["contract_version"] == stage["contract_version"]
    assert files == [file_reference(path) for path in stage["files"]]
    assert stage["command"] == stage["validator"] == ["python", "-m", "models.run_ml"]
    selection = read_json("tests/fixtures/pipeline_ml_input_manifest.json")
    assert selection["output_checksums"] == [
        file_reference("tests/fixtures/pipeline_ml_fixture.csv")
    ]
    assert selection["counts"]["sample_events"] == 20


def test_different_protocols_are_rejected_before_any_model_work(tmp_path):
    export = yaml.safe_load(Path("configs/serving_export.yaml").read_text())
    export["evaluation_protocol"] = str(tmp_path / "different-protocol.yaml")
    export_path = tmp_path / "export.yaml"
    export_path.write_text(yaml.safe_dump(export))
    settings = yaml.safe_load(Path("configs/ml_pipeline.yaml").read_text())
    settings["export_config"] = str(export_path)
    config = tmp_path / "ml.yaml"
    config.write_text(yaml.safe_dump(settings))
    with pytest.raises(ValueError, match="same protocol"):
        run_ml.load_components(config)


def test_failure_leaves_no_outer_receipt_and_never_overwrites_attempt(
    tmp_path, monkeypatch
):
    source = tmp_path / "silver.json"
    source.write_text("{}")
    args = SimpleNamespace(
        input=str(tmp_path / "input"),
        input_manifest=str(source),
        output=str(tmp_path / "output"),
        config="configs/ml_pipeline.yaml",
        run_id="failure",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
    )
    calls = []

    def fail_preparation(*_):
        calls.append("prepare")
        raise ValueError("injected preparation failure")

    monkeypatch.setattr(run_ml.prepare_training_data, "run_stage", fail_preparation)
    monkeypatch.setattr(
        run_ml.run_als,
        "run_stage",
        lambda *_: pytest.fail("must stop before comparison"),
    )
    spark = SimpleNamespace(sparkContext=SimpleNamespace(master="local[2]"))
    with pytest.raises(ValueError, match="preparation failure"):
        run_ml.run_stage(spark, args)
    root = Path(attempt_path(args.output, args.run_id, "ml", args.attempt_id))
    assert root.exists() and not (root / "manifest.json").exists()
    with pytest.raises(FileExistsError):
        run_ml.run_stage(spark, args)
    assert calls == ["prepare"]


def test_inventory_includes_child_model_metadata_but_not_outer_receipt_or_crc(tmp_path):
    model = tmp_path / "children" / "model"
    model.mkdir(parents=True)
    (model / "metadata.json").write_text("{}")
    (model / ".metadata.crc").write_bytes(b"crc")
    (tmp_path / "manifest.json").write_text("{}")
    assert run_ml.artifact_paths(tmp_path.resolve()) == [
        (model / "metadata.json").resolve()
    ]


@pytest.fixture(scope="module")
def completed_pipeline(tmp_path_factory):
    root = tmp_path_factory.mktemp("runner-real-ml-fixture")
    als = yaml.safe_load(Path("configs/als.yaml").read_text())
    als["limits"]["max_train_interactions"] = 1
    als_path = root / "als.yaml"
    als_path.write_text(yaml.safe_dump(als))
    settings = yaml.safe_load(Path("configs/ml_pipeline.yaml").read_text())
    settings["als_config"] = str(als_path)
    ml_path = root / "ml.yaml"
    ml_path.write_text(yaml.safe_dump(settings))
    pipeline = yaml.safe_load(Path("configs/pipeline_ml_local.yaml").read_text())
    pipeline["stages"]["ml"]["config"] = str(ml_path)
    pipeline["stages"]["ml"]["files"] = [
        str(als_path) if path == "configs/als.yaml" else path
        for path in pipeline["stages"]["ml"]["files"]
    ]
    config_path = root / "pipeline.yaml"
    config_path.write_text(yaml.safe_dump(pipeline))
    package = root / "source.zip"
    with zipfile.ZipFile(package, "w") as archive:
        for path in sorted(Path("src").rglob("*.py")):
            archive.write(path, path.relative_to("src").as_posix())
    # A relative output root exposes accidental URI normalization in adapters.
    output = os.path.relpath(root / "runs", Path.cwd())
    args = SimpleNamespace(
        input="tests/fixtures/pipeline_ml_input_manifest.json",
        output=output,
        config=str(config_path),
        run_id="real-ml-fixture",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=str(package),
        reuse_summary=None,
    )
    first = runner.run_pipeline(args)
    assert first["status"] == "failed"
    assert first["stages"]["bronze_to_silver"]["status"] == "completed"
    assert first["stages"]["analytics"]["status"] == "completed"
    assert first["stages"]["ml"]["status"] == "failed"
    assert (
        "exceeds ALS local limits"
        in (Path(first["logs"]) / "ml.stderr.log").read_text()
    ), first["stages"]["ml"]
    failed_root = Path(attempt_path(output, args.run_id, "ml", "01"))
    assert not (failed_root / "manifest.json").exists()
    accepted = {}
    for name in ("bronze_to_silver", "analytics"):
        reference = first["stages"][name]["accepted_manifest"]
        accepted[name] = (reference, Path(reference["uri"]).read_bytes())
    als["limits"]["max_train_interactions"] = 100000
    als_path.write_text(yaml.safe_dump(als))
    args.attempt_id = "02"
    args.reuse_summary = str(Path(first["output_uri"]) / "pipeline_summary.json")
    second = runner.run_pipeline(args)
    assert second["status"] == "completed", second["stages"]["ml"].get("error")
    assert [second["stages"][name]["status"] for name in runner.STAGES] == [
        "reused",
        "reused",
        "completed",
    ]
    for name, (reference, content) in accepted.items():
        assert second["stages"][name]["accepted_manifest"] == reference
        assert Path(reference["uri"]).read_bytes() == content
    ml = second["stages"]["ml"]["accepted_manifest"]
    args.attempt_id = "03"
    args.reuse_summary = str(Path(second["output_uri"]) / "pipeline_summary.json")
    third = runner.run_pipeline(args)
    assert third["status"] == "completed"
    assert all(stage["status"] == "reused" for stage in third["stages"].values())
    assert third["stages"]["ml"]["accepted_manifest"] == ml
    return {
        "reference": ml,
        "manifest": read_json(ml["uri"]),
        "als_path": als_path,
        "package": package,
    }


def test_runner_executes_real_silver_ml_and_exports_all_generation_users(
    completed_pipeline,
):
    case = completed_pipeline
    manifest = case["manifest"]
    validate_stage_metadata(manifest)
    run_ml.validate_ml_manifest(manifest)
    assert manifest["stage"] == "ml" and manifest["attempt_id"] == "02"
    assert manifest["python_package"] == file_reference(str(case["package"]))
    assert manifest["final_test_data_read"] is False
    counts = manifest["counts"]
    assert counts["development_silver_events"] == 20
    assert counts["train_events"] == counts["holdout_events"] == 10
    assert counts["train_interactions"] == 6
    assert counts["evaluation_users"] == 2
    assert counts["generated_users"] == counts["served_users"] == 3
    assert counts["missing_prediction_users"] == 0
    root = Path(manifest["output_uri"]).resolve()
    assert all(
        Path(ref["uri"]).resolve().is_relative_to(root)
        for ref in manifest["output_checksums"]
    )
    handoff = read_json(manifest["children"]["serving"]["uri"])
    validate_serving_manifest(handoff)
    assert handoff["model_version"] == manifest["model_version"]
    assert handoff["outputs"] == manifest["outputs"]


def test_owner_cli_validates_without_starting_spark(completed_pipeline, monkeypatch):
    monkeypatch.setattr(
        run_ml,
        "create_stage_spark",
        lambda *_: pytest.fail("validator must not start Spark"),
    )
    assert run_ml.main(["--manifest", completed_pipeline["reference"]["uri"]]) == 0


@pytest.mark.parametrize(
    "damage",
    [
        "wrong_stage",
        "missing_package",
        "missing_child",
        "foreign_output",
        "wrong_population",
    ],
)
def test_runner_receipt_rejects_inconsistent_metadata(completed_pipeline, damage):
    manifest = deepcopy(completed_pipeline["manifest"])
    if damage == "wrong_stage":
        manifest["stage"] = "als_development"
    elif damage == "missing_package":
        del manifest["python_package"]
    elif damage == "missing_child":
        del manifest["children"]["comparison"]
    elif damage == "foreign_output":
        manifest["output_checksums"][0]["uri"] = "outside.parquet"
    else:
        manifest["counts"]["served_users"] += 1
    with pytest.raises(ValueError, match="ML|package|children"):
        run_ml.validate_ml_manifest(manifest)


def test_reuse_rejects_changed_component_config(completed_pipeline):
    path = completed_pipeline["als_path"]
    original = path.read_bytes()
    try:
        settings = yaml.safe_load(original)
        settings["limits"]["max_train_interactions"] = 50000
        path.write_text(yaml.safe_dump(settings))
        with pytest.raises(ValueError, match="config/file/protocol identities"):
            run_ml.validate_ml_manifest(completed_pipeline["manifest"])
    finally:
        path.write_bytes(original)


def test_cli_rejects_unsupported_access_before_spark(monkeypatch):
    monkeypatch.setattr(
        run_ml, "create_stage_spark", lambda *_: pytest.fail("must reject before Spark")
    )
    args = [
        "--input",
        "gs://unapproved/silver",
        "--input-manifest",
        "manifest.json",
        "--output",
        "artifacts",
        "--config",
        "configs/ml_pipeline.yaml",
        "--run-id",
        "test",
        "--attempt-id",
        "01",
        "--code-sha",
        "a" * 40,
    ]
    assert run_ml.main(args) == 1
    with pytest.raises(SystemExit):
        run_ml.main(["--manifest", "manifest.json", "--input", "silver"])
    with pytest.raises(SystemExit):
        run_ml.main(["--input", "silver"])
