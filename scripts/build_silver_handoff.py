"""Bundle one local Silver run and its ETL/cohort selection with recorded bytes."""

import argparse
from contextlib import chdir
from pathlib import Path
import shutil
import sys
import zipfile

from common.manifest import validate_local_files, validate_manifest
from common.storage import file_reference, read_json, write_json


def relative_path(uri):
    path = Path(uri)
    if path.is_absolute() or ".." in path.parts or ":" in uri or "\\" in uri:
        raise ValueError(f"handoff requires repo-relative paths: {uri}")
    return path


def build_handoff(manifest_uri, output, project_config_snapshot=None):
    manifest_path = relative_path(manifest_uri)
    manifest = read_json(manifest_uri)
    validate_manifest(manifest)
    if manifest["stage"] != "bronze_to_silver":
        raise ValueError("handoff requires a completed Silver manifest")
    references = [
        file_reference(manifest_uri),
        *manifest["input_manifests"],
        *manifest["input_sources"],
        *manifest["output_checksums"],
        manifest["config"],
    ]
    if manifest["python_package"]:
        references.append(manifest["python_package"])
    # The selection records full-source size/mtime only; copy its bounded outputs,
    # never the unselected multi-GB raw files named in its input_sources.
    for upstream in manifest["input_manifests"]:
        selection = read_json(relative_path(upstream["uri"]).as_posix())
        if selection.get("status") != "completed" or selection.get("stage") not in {
            "etl_sample",
            "development_cohort",
        }:
            raise ValueError("handoff requires a completed local ETL/cohort selection")
        references.extend(
            [selection["config"], selection["shared_config"]]
            + selection["output_checksums"]
        )

    sources = {}
    for ref in references:
        destination = relative_path(ref["uri"])
        source = destination
        if ref["uri"] == "configs/project.yaml" and project_config_snapshot:
            source = Path(project_config_snapshot)
        actual = file_reference(source.as_posix())
        if any(actual[key] != ref[key] for key in ("sha256", "bytes") if key in ref):
            raise ValueError(f"checksum/size mismatch: {ref['uri']}")
        sources[destination] = source

    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    snapshot = output / "snapshot"
    for destination, source in sources.items():
        target = snapshot / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    with chdir(snapshot):
        validate_local_files(read_json(manifest_path.as_posix()))

    archive = output / "silver-handoff.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as target:
        for path in sorted(snapshot.rglob("*")):
            if path.is_file():
                info = zipfile.ZipInfo(
                    path.relative_to(snapshot).as_posix(), (1980, 1, 1, 0, 0, 0)
                )
                info.compress_type = zipfile.ZIP_DEFLATED
                target.writestr(info, path.read_bytes())
    receipt = {
        "status": "prepared_consumer_acceptance_pending",
        "manifest": file_reference(manifest_uri),
        "archive": file_reference(archive.as_posix()),
        "counts": manifest["counts"],
        "files": len(sources),
        "snapshot_validation": "passed",
        "project_config_snapshot": (
            file_reference(str(project_config_snapshot))
            if project_config_snapshot
            else None
        ),
    }
    write_json((output / "bundle.json").as_posix(), receipt)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--project-config-snapshot")
    args = parser.parse_args(argv)
    try:
        receipt = build_handoff(
            args.manifest, args.output, args.project_config_snapshot
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Silver handoff failed: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: {receipt['files']} files; archive={receipt['archive']['uri']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
