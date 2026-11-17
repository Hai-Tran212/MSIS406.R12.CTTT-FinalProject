"""Build one deterministic source zip and copy the existing configs/lock for upload."""

import argparse
from pathlib import Path
import shutil
import zipfile

from common.storage import file_reference, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    package = args.output / "project.zip"
    with zipfile.ZipFile(package, "x", compression=zipfile.ZIP_DEFLATED) as target:
        for path in sorted(Path("src").rglob("*.py")):
            info = zipfile.ZipInfo(
                path.relative_to("src").as_posix(), (1980, 1, 1, 0, 0, 0)
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(info, path.read_bytes())
    files = [package]
    for path in [
        *map(
            Path,
            [
                "configs/project.yaml",
                "configs/data_contract.yaml",
                "configs/sampling.yaml",
                "configs/ml_pipeline.yaml",
                "configs/evaluation_protocol.yaml",
                "configs/als.yaml",
                "configs/als_eval_only.yaml",
                "configs/popularity.yaml",
                "configs/serving_export.yaml",
            ],
        ),
        Path("requirements/common.txt"),
        Path("src/ingestion/cloud_smoke.py"),
        Path("src/processing/bronze_to_silver.py"),
        Path("src/models/run_ml.py"),
    ]:
        destination = args.output / path.name
        shutil.copyfile(path, destination)
        files.append(destination)
    write_json(
        (args.output / "package_manifest.json").as_posix(),
        {
            "status": "prepared",
            "files": [file_reference(path.as_posix()) for path in files],
        },
    )
    print(f"Prepared {package}; dependencies remain in common.txt, not inside the zip")


if __name__ == "__main__":
    main()
