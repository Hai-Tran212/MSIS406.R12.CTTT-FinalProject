"""Exercise actual ML stages through fake GCS transport and local Spark.

Intuition: URI handling and provenance must work before spending cloud budget.
Schema: the same synthetic Silver rows, unchanged YAML graph and real receipts.
Pipeline: map GCS objects to temporary files -> run real preparation/ALS/export
-> validate receipts -> inject drift/failure. Hadoop/GCS auth and multi-node
execution remain separate live-smoke requirements; this test does not prove them.
"""

from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import urlsplit

from google.api_core.exceptions import PreconditionFailed
from pyspark.ml.util import JavaMLReader, JavaMLWriter
from pyspark.sql.readwriter import DataFrameReader, DataFrameWriter
import pytest

from common import storage
from common.config import load_yaml
from models import run_ml
from models.artifacts import artifact_path, check_execution
import build_job_package


@pytest.fixture
def objects(tmp_path, monkeypatch):
    """Implement only the object operations used by common.storage; no ADC."""
    root = tmp_path / "objects"
    opened, listed = [], []

    def local(uri):
        parsed = urlsplit(str(uri))
        return root / parsed.netloc / parsed.path.lstrip("/")

    class Bucket:
        def __init__(self, name):
            self.name = name

        def list_blobs(self, prefix, max_results=None):
            listed.append(prefix)
            paths = sorted((root / self.name).rglob("*"))
            matches = [
                SimpleNamespace(name=path.relative_to(root / self.name).as_posix())
                for path in paths
                if path.is_file()
                and path.relative_to(root / self.name).as_posix().startswith(prefix)
            ]
            return iter(matches[:max_results] if max_results else matches)

    class Blob:
        def __init__(self, uri):
            parsed = urlsplit(uri)
            self.bucket = Bucket(parsed.netloc)
            self.name = parsed.path.lstrip("/")
            self.path = local(uri)
            self.uri = uri

        def exists(self):
            return self.path.is_file()

        def reload(self):
            if not self.exists():
                raise FileNotFoundError(self.uri)

        def open(self, mode):
            opened.append(self.uri)
            return self.path.open(mode)

        def upload_from_string(self, payload, content_type, if_generation_match):
            assert if_generation_match == 0
            self.path.parent.mkdir(parents=True, exist_ok=True)
            try:
                with self.path.open("x", encoding="utf-8") as target:
                    target.write(payload)
            except FileExistsError as exc:
                raise PreconditionFailed("object exists") from exc

    monkeypatch.setattr(storage, "gcs_blob", Blob)
    monkeypatch.setattr(
        storage.storage, "Client", lambda: pytest.fail("must never resolve real ADC")
    )
    return SimpleNamespace(root=root, local=local, opened=opened, listed=listed)


@pytest.mark.parametrize(
    "uri", ["gs://", "gs://b/a/../x", "gs://b/a?x=1", "gs://b/a%2fx", "https://b/x"]
)
def test_invalid_remote_identities_fail_without_io(uri):
    with pytest.raises(ValueError):
        artifact_path(uri)


def test_gcs_namespaces_inventory_and_atomic_reservation(objects):
    root = artifact_path("gs://test/runs/run_id=r/stage=ml/attempt_id=01")
    assert root.as_posix().startswith("gs://test/")
    assert (root / "children").is_relative_to(root)
    assert not artifact_path("gs://test/runs-other/x").is_relative_to(root)
    assert not artifact_path("gs://other/runs/x").is_relative_to(root)
    root.mkdir(parents=True, exist_ok=False)
    with pytest.raises(FileExistsError):
        root.mkdir(parents=True, exist_ok=False)
    storage.write_json((root / "receipt.json").as_posix(), {"status": "test"})
    assert {path.name for path in root.rglob("*")} == {"_ATTEMPT.json", "receipt.json"}
    with pytest.raises(PreconditionFailed):
        storage.write_json((root / "receipt.json").as_posix(), {})


def test_flat_distributed_configs_resolve_without_a_checkout(tmp_path, monkeypatch):
    for path in Path("configs").glob("*.yaml"):
        shutil.copyfile(path, tmp_path / path.name)
    monkeypatch.chdir(tmp_path)
    settings, protocol, files = run_ml.load_components("ml_pipeline.yaml")
    assert settings["als_config"] == "als.yaml"
    assert (
        Path(protocol["silver_contract"]).resolve() == tmp_path / "data_contract.yaml"
    )
    assert len(files) == 6


def test_packaged_ml_driver_and_config_graph_work_outside_checkout(
    tmp_path, monkeypatch
):
    output = tmp_path / "bundle"
    monkeypatch.setattr(sys, "argv", ["build_job_package", "--output", str(output)])
    build_job_package.main()
    assert (output / "run_ml.py").is_file()
    environment = {**os.environ, "PYTHONPATH": str(output / "project.zip")}
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from models.run_ml import load_components; "
            "assert len(load_components('ml_pipeline.yaml')[2]) == 6",
        ],
        cwd=output,
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr


def test_remote_yaml_cannot_escape_its_bundle(objects):
    uri = "gs://test/configs/bad.yaml"
    storage.write_json(uri, {"child": "../outside.yaml"})
    with pytest.raises(ValueError, match="bundle"):
        load_yaml(uri, ("child",))


def test_mixed_storage_is_rejected_before_credentials():
    args = SimpleNamespace(storage="gcs", input="gs://test/silver", output="local")
    with pytest.raises(ValueError, match="storage mode"):
        check_execution(args, "yarn")


def test_local_config_cannot_trigger_remote_io(tmp_path):
    path = tmp_path / "local.yaml"
    path.write_text("child: gs://unapproved/config.yaml\n")
    with pytest.raises(ValueError, match="local config"):
        load_yaml(path, ("child",))


def test_localized_driver_config_must_match_original_before_spark(
    objects, tmp_path, monkeypatch
):
    local = tmp_path / "ml_pipeline.yaml"
    local.write_text("different bytes")
    remote = "gs://test/configs/ml_pipeline.yaml"
    storage.write_json(remote, {"mode": "development"})
    monkeypatch.setattr(
        run_ml,
        "create_stage_spark",
        lambda *_: pytest.fail("must reject drift before Spark"),
    )
    args = [
        "--storage",
        "gcs",
        "--input",
        "gs://test/silver",
        "--input-manifest",
        "gs://test/input.json",
        "--output",
        "gs://test/runs",
        "--config",
        str(local),
        "--config-uri",
        remote,
        "--run-id",
        "test",
        "--attempt-id",
        "01",
        "--code-sha",
        "a" * 40,
    ]
    assert run_ml.main(args) == 1


def test_remote_stage_chain_and_final_isolation(spark, upstream, objects, monkeypatch):
    """Mock transport, not ML: Spark still writes/reads/fits the real model."""
    source_root, source_manifest = upstream
    remote_root = "gs://test/silver-snapshot"
    shutil.copytree(source_root, objects.local(remote_root + "/silver"))
    source = json.loads(source_manifest.read_text())
    source["output_uri"] = remote_root
    source["output_checksums"] = [
        {
            **ref,
            "uri": remote_root
            + "/silver/"
            + Path(ref["uri"]).relative_to(source_root).as_posix(),
        }
        for ref in source["output_checksums"]
    ]
    input_manifest = remote_root + "/manifest.json"
    storage.write_json(input_manifest, source)
    for path in Path("configs").glob("*.yaml"):
        target = objects.local("gs://test/bundle/configs/" + path.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)

    def transport(value):
        return (
            objects.local(value).as_posix() if str(value).startswith("gs://") else value
        )

    parquet_read, parquet_write = DataFrameReader.parquet, DataFrameWriter.parquet
    option, model_save, model_load = (
        DataFrameReader.option,
        JavaMLWriter.save,
        JavaMLReader.load,
    )
    monkeypatch.setattr(
        DataFrameReader,
        "parquet",
        lambda self, *paths, **kw: parquet_read(self, *map(transport, paths), **kw),
    )
    monkeypatch.setattr(
        DataFrameWriter,
        "parquet",
        lambda self, path, **kw: parquet_write(self, transport(path), **kw),
    )
    monkeypatch.setattr(
        DataFrameReader,
        "option",
        lambda self, key, value: option(
            self, key, transport(value) if key == "basePath" else value
        ),
    )
    monkeypatch.setattr(
        JavaMLWriter, "save", lambda self, path: model_save(self, transport(path))
    )
    monkeypatch.setattr(
        JavaMLReader, "load", lambda self, path: model_load(self, transport(path))
    )
    args = SimpleNamespace(
        input=remote_root + "/silver",
        input_manifest=input_manifest,
        output="gs://test/runs",
        config="gs://test/bundle/configs/ml_pipeline.yaml",
        run_id="remote-fixture",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
        storage="gcs",
    )
    manifest = run_ml.run_stage(spark, args)
    run_ml.validate_ml_manifest(manifest)
    monkeypatch.setattr(
        run_ml,
        "create_stage_spark",
        lambda *_: pytest.fail("validator must not start Spark"),
    )
    receipt = manifest["output_uri"] + "/manifest.json"
    assert run_ml.main(["--manifest", receipt]) == 1
    assert run_ml.main(["--storage", "gcs", "--manifest", receipt]) == 0
    assert manifest["counts"]["served_users"] == 3
    assert manifest["counts"]["evaluation_users"] == 2
    assert manifest["final_test_data_read"] is False
    assert all(
        ref["uri"].startswith("gs://test/runs/") for ref in manifest["output_checksums"]
    )
    for uri in objects.opened + objects.listed:
        if "/silver/event_date=" in uri:
            day = uri.split("event_date=", 1)[1].split("/", 1)[0]
            assert "2019-10-01" <= day < "2019-11-15"
    with pytest.raises(FileExistsError):
        run_ml.run_stage(spark, args)

    config_path = objects.local("gs://test/bundle/configs/als.yaml")
    original = config_path.read_bytes()
    try:
        config_path.write_bytes(
            original.replace(
                b"max_train_interactions: 100000", b"max_train_interactions: 50000"
            )
        )
        with pytest.raises(ValueError, match="identities"):
            run_ml.validate_ml_manifest(manifest)
    finally:
        config_path.write_bytes(original)

    # A valid receipt cannot be reused after an artifact disappears.
    damaged = deepcopy(manifest)
    objects.local(damaged["outputs"]["top_k_serving"]["uri"]).joinpath(
        "_SUCCESS"
    ).unlink()
    with pytest.raises(ValueError, match="inventory"):
        run_ml.validate_ml_manifest(damaged)


def test_failed_remote_attempt_never_publishes_outer_receipt(objects, monkeypatch):
    args = SimpleNamespace(
        input="gs://test/silver",
        input_manifest="gs://test/input.json",
        output="gs://test/runs",
        config="gs://test/bundle/configs/ml_pipeline.yaml",
        run_id="failure",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
        storage="gcs",
    )
    for path in Path("configs").glob("*.yaml"):
        target = objects.local("gs://test/bundle/configs/" + path.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    storage.write_json(args.input_manifest, {})

    def fail(*_):
        raise RuntimeError("injected Spark failure")

    monkeypatch.setattr(run_ml.prepare_training_data, "run_stage", fail)
    with pytest.raises(RuntimeError, match="injected"):
        run_ml.run_stage(
            SimpleNamespace(sparkContext=SimpleNamespace(master="yarn")), args
        )
    root = artifact_path(args.output) / "run_id=failure/stage=ml/attempt_id=01"
    assert root.exists()
    assert not (root / "manifest.json").is_file()
