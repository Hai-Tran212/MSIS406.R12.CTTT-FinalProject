"""Exercise M3 with real M2 exports, then inject handoff and store failures.

Intuition: independent module fixtures cannot prove that K, raw IDs and version
identities line up. Fit the real synthetic chain once and consume its Parquet.
Consumer checks may open export files only, never training/protocol dependencies.
"""

from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from common import storage
from common.storage import output_references, read_json, write_json
from models import run_ml
from serving import load_ml_export as consumer
from serving.schema import collection_name
from serving.store import (
    MemoryStore,
    activate_version,
    read_recommendations,
    write_version,
)


@pytest.fixture(scope="module")
def config():
    return consumer.load_integration_config("configs/serving_ml_local.yaml")[0]


@pytest.fixture(scope="module")
def export(spark, upstream, tmp_path_factory):
    root = tmp_path_factory.mktemp("consumer-real-ml")
    outer = run_ml.run_stage(
        spark,
        SimpleNamespace(
            input=str(upstream[0]),
            input_manifest=str(upstream[1]),
            output=str(root),
            config="configs/ml_pipeline.yaml",
            run_id="consumer",
            attempt_id="01",
            code_sha="a" * 40,
            python_package=None,
        ),
    )
    path = outer["children"]["serving"]["uri"]
    return path, read_json(path)


def test_config_uses_protocol_without_changing_m3_fixture(config):
    assert config["k_requested"] == 10
    assert consumer.load_yaml("configs/serving.yaml")["k_requested"] == 3


def test_real_export_supports_exact_known_unknown_reads(
    spark, export, config, monkeypatch
):
    path, manifest = export
    root = Path(manifest["output_uri"]).resolve()
    original = storage.open_binary
    opened = []

    @contextmanager
    def exports_only(uri):
        candidate = Path(uri).resolve()
        assert candidate.is_relative_to(root), "consumer followed training provenance"
        opened.append(candidate)
        with original(uri) as source:
            yield source

    monkeypatch.setattr(storage, "open_binary", exports_only)
    store = MemoryStore()
    result = consumer.load_export(spark, path, config, store)
    assert result.served_users == 3
    assert store.get_pointer(config["pointer_path"]) is None
    activate_version(store, result.model_version, "fixture-evaluation", config)
    rows = spark.read.parquet(manifest["outputs"]["top_k_serving"]["uri"]).collect()
    users = set()
    for row in rows:
        expected = row.asDict(recursive=True)
        users.add(str(row.user_id))
        actual = read_recommendations(store, str(row.user_id), config)
        assert actual == {**expected, "source": "personalized"}
        assert actual["k_requested"] == 10 and actual["k_effective"] == 3
    fallback = spark.read.parquet(
        manifest["outputs"]["popularity_fallback"]["uri"]
    ).first()
    unknown = 1
    while str(unknown) in users:
        unknown += 1
    assert read_recommendations(store, str(unknown), config) == {
        "model_version": result.model_version,
        "recommendations": fallback.asDict(recursive=True)["recommendations"],
        "source": "popularity_fallback",
    }
    assert opened and result.fallback_written


@pytest.mark.parametrize(
    "damage", ["requested_k", "protocol", "limit", "cloud_reference"]
)
def test_header_fails_before_spark_or_store(export, config, tmp_path, damage):
    path, original = export
    settings = dict(config)
    if damage == "requested_k":
        settings["k_requested"] = 3
    elif damage == "limit":
        settings["max_served_users"] = 2
    else:
        manifest = deepcopy(original)
        if damage == "protocol":
            manifest["protocol"]["sha256"] = "f" * 64
        else:
            manifest["input_manifests"][0]["uri"] = "gs://unapproved/training.json"
        path = tmp_path / "manifest.json"
        write_json(str(path), manifest)
    store = MemoryStore()
    with pytest.raises(ValueError, match="k_requested|protocol|scope|cloud"):
        consumer.load_export(None, path, settings, store)
    assert not store.collections and not store.completed and not store.pointers


@pytest.mark.parametrize(
    "damage", ["fallback_version", "duplicate_user", "short_fallback", "checksum"]
)
def test_corrupt_bundle_never_writes_store(spark, export, config, tmp_path, damage):
    _, original = export
    manifest = deepcopy(original)
    manifest["output_uri"] = str(tmp_path)
    for name, output in manifest["outputs"].items():
        frame = spark.read.parquet(output["uri"])
        rows = [row.asDict(recursive=True) for row in frame.collect()]
        if name == "popularity_fallback" and damage == "fallback_version":
            rows[0]["model_version"] = "different-version"
        elif name == "popularity_fallback" and damage == "short_fallback":
            rows[0]["recommendations"].pop()
        elif name == "top_k_serving" and damage == "duplicate_user":
            rows.append(deepcopy(rows[0]))
        output["uri"] = str(tmp_path / name)
        spark.createDataFrame(rows, frame.schema).write.parquet(output["uri"])
    manifest["output_checksums"] = output_references(str(tmp_path))
    path = tmp_path / "manifest.json"
    write_json(str(path), manifest)
    if damage == "checksum":
        with Path(manifest["output_checksums"][0]["uri"]).open("ab") as target:
            target.write(b"checksum-drift")
    store = MemoryStore()
    with pytest.raises(ValueError, match="invalid|duplicate|checksums"):
        consumer.load_export(spark, path, config, store)
    assert not store.collections and not store.completed and not store.pointers


@pytest.mark.parametrize("failure", ["write", "readback"])
def test_failed_version_preserves_pointer_and_cannot_activate(
    spark, export, config, failure
):
    path, manifest = export
    target = collection_name(config, manifest["model_version"])

    class CorruptReadStore(MemoryStore):
        def get_document(self, collection, document_id):
            value = super().get_document(collection, document_id)
            if collection == target and value is not None:
                return {**value, "model_version": "corrupt-readback"}
            return value

    store = CorruptReadStore() if failure == "readback" else MemoryStore()
    row = (
        spark.read.parquet(manifest["outputs"]["top_k_serving"]["uri"])
        .first()
        .asDict(recursive=True)
    )
    row["model_version"] = "previous-version"
    write_version(store, [row], row["model_version"], row["recommendations"], 1, config)
    previous = activate_version(
        store, row["model_version"], "previous-evaluation", config
    )["active"]
    if failure == "write":
        store.fail_after = 3  # Two old documents plus the first new user.
    with pytest.raises((RuntimeError, ValueError), match="write failure|read-back"):
        consumer.load_export(spark, path, config, store)
    assert store.get_pointer(config["pointer_path"]) == previous
    assert target not in store.completed
    with pytest.raises(ValueError, match="not complete"):
        activate_version(store, manifest["model_version"], "new-evaluation", config)


def test_existing_version_keeps_its_completion_marker(spark, export, config):
    store = MemoryStore()
    consumer.load_export(spark, export[0], config, store)
    completed = deepcopy(store.completed)
    with pytest.raises(ValueError, match="already exists"):
        consumer.load_export(spark, export[0], config, store)
    assert store.completed == completed


def test_cli_reports_readback_and_never_overwrites_report(
    spark, export, tmp_path, monkeypatch
):
    monkeypatch.setattr(consumer, "create_local_spark", lambda _: spark)
    monkeypatch.setattr(spark, "stop", lambda: None)
    report = tmp_path / "readback.json"
    arguments = ["--manifest", str(export[0]), "--output", str(report)]
    assert consumer.main(arguments) == 0
    result = read_json(str(report))
    assert result["status"] == "PASS"
    assert result["served_users"] == result["known_user_readbacks"] == 3
    assert result["k_requested"] == 10 and result["k_effective"] == 3
    assert result["unknown_user_fallback"] is True
    assert result["consumer_acceptance"] == "pending"
    assert result["active_release_changed"] is False
    assert result["final_test_data_read"] is False
    original = report.read_bytes()
    monkeypatch.setattr(
        consumer, "create_local_spark", lambda _: pytest.fail("report exists")
    )
    assert consumer.main(arguments) == 1
    assert report.read_bytes() == original


def test_cli_rejects_cloud_before_starting_spark(tmp_path, monkeypatch):
    monkeypatch.setattr(
        consumer, "create_local_spark", lambda _: pytest.fail("cloud I/O")
    )
    assert (
        consumer.main(
            [
                "--manifest",
                "gs://unapproved/export.json",
                "--output",
                str(tmp_path / "report.json"),
            ]
        )
        == 1
    )
