"""Keep handoff bytes immutable and exclude the full source from a sample bundle."""

from contextlib import chdir
from pathlib import Path
import zipfile

import pytest

from build_silver_handoff import build_handoff
from common.manifest import validate_local_files
from common.storage import file_reference, read_json, write_json


@pytest.fixture(params=["etl_sample", "development_cohort"])
def handoff(tmp_path, monkeypatch, request):
    monkeypatch.chdir(tmp_path)
    for name in (
        "configs/project.yaml",
        "configs/data_contract.yaml",
        "configs/sampling.yaml",
        "data/samples/events.csv",
        "artifacts/silver/events.parquet",
    ):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"synthetic bundler bytes\n")
    write_json(
        "data/samples/manifest.json",
        {
            "status": "completed",
            "stage": request.param,
            "config": file_reference("configs/sampling.yaml"),
            "shared_config": file_reference("configs/project.yaml"),
            "output_checksums": [file_reference("data/samples/events.csv")],
            "input_sources": [{"uri": "data/raw/not_available.csv", "bytes": 10**10}],
        },
    )
    uri = "artifacts/silver/manifest.json"
    write_json(
        uri,
        {
            "status": "completed",
            "stage": "bronze_to_silver",
            "run_id": "test",
            "attempt_id": "01",
            "code_sha": "a" * 40,
            "contract_version": "1.0.0",
            "config": file_reference("configs/data_contract.yaml"),
            "input_sources": [
                file_reference("configs/project.yaml"),
                file_reference("data/samples/events.csv"),
            ],
            "input_manifests": [file_reference("data/samples/manifest.json")],
            "python_package": None,
            "output_uri": "artifacts/silver",
            "output_checksums": [file_reference("artifacts/silver/events.parquet")],
            "counts": {
                "etl_input_events": 1,
                "silver_events": 1,
                "duplicates_removed": 0,
                "quarantine_events": 0,
            },
            "duration_seconds": 0,
        },
    )
    return uri


def test_original_snapshot_restores_validation_without_changing_checkout(handoff):
    original = Path(handoff).read_bytes()
    snapshot = Path("original-project.yaml")
    snapshot.write_bytes(Path("configs/project.yaml").read_bytes())
    Path("configs/project.yaml").write_bytes(b"changed after run\n")
    with pytest.raises(ValueError, match="checksum/size mismatch"):
        build_handoff(handoff, "rejected")
    assert not Path("rejected").exists()
    receipt = build_handoff(handoff, "bundle", snapshot)
    assert receipt["snapshot_validation"] == "passed"
    assert Path(handoff).read_bytes() == original
    assert Path("configs/project.yaml").read_bytes() == b"changed after run\n"
    with zipfile.ZipFile(receipt["archive"]["uri"]) as archive:
        assert "data/raw/not_available.csv" not in archive.namelist()
        archive.extractall("received")
    with chdir("received"):
        validate_local_files(read_json(handoff))
    second = build_handoff(handoff, "second-bundle", snapshot)
    assert receipt["archive"]["sha256"] == second["archive"]["sha256"]
    with pytest.raises(FileExistsError):
        build_handoff(handoff, "bundle", snapshot)


@pytest.mark.parametrize(
    "changed", ["artifacts/silver/events.parquet", "data/samples/manifest.json"]
)
def test_tampered_artifacts_are_rejected(handoff, changed):
    Path(changed).write_bytes(b"{}" if changed.endswith(".json") else b"tampered")
    with pytest.raises(ValueError):
        build_handoff(handoff, "rejected")
    assert not Path("rejected").exists()


def test_reference_cannot_escape_snapshot(handoff):
    manifest = read_json(handoff)
    manifest["output_checksums"][0]["uri"] = "../outside.parquet"
    Path(handoff).unlink()
    write_json(handoff, manifest)
    with pytest.raises(ValueError, match="repo-relative"):
        build_handoff(handoff, "rejected")
    assert not Path("rejected").exists()


@pytest.mark.parametrize(
    "status,stage",
    [("failed", "development_cohort"), ("completed", "ml_sample")],
)
def test_incomplete_or_unsupported_selection_is_rejected(handoff, status, stage):
    selection_path = Path("data/samples/manifest.json")
    selection = read_json(selection_path.as_posix())
    selection.update(status=status, stage=stage)
    selection_path.unlink()
    write_json(selection_path.as_posix(), selection)
    manifest = read_json(handoff)
    manifest["input_manifests"] = [file_reference(selection_path.as_posix())]
    Path(handoff).unlink()
    write_json(handoff, manifest)
    with pytest.raises(ValueError, match="completed local ETL/cohort"):
        build_handoff(handoff, "rejected")
    assert not Path("rejected").exists()
