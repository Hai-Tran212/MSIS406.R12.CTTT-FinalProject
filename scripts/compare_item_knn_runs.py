"""Compare declared identities and all seven persisted ItemKNN tables exactly."""

import argparse
import math

from common.spark import create_local_spark
from common.storage import file_reference, read_json, write_json
from models.run_item_knn import (
    TABLE_SCHEMAS,
    compare_frames,
    validate_item_knn_manifest,
)


def compare_headers(expected, actual):
    for key in (
        "code_sha",
        "config",
        "protocol",
        "popularity_config",
        "input_manifests",
        "input_uri",
        "method_version",
        "protocol_version",
        "generation_scope",
        "counts",
    ):
        if expected[key] != actual[key]:
            raise ValueError(f"rerun identity differs: {key}")


def compare(spark, expected_path, actual_path):
    expected, actual = read_json(expected_path), read_json(actual_path)
    compare_headers(expected, actual)
    for manifest in (expected, actual):
        validate_item_knn_manifest(manifest)
    a, b = read_json(expected["metrics"]["uri"]), read_json(actual["metrics"]["uri"])
    for key, value in a.items():
        if isinstance(value, float):
            if not math.isclose(value, b[key], rel_tol=0, abs_tol=1e-6):
                raise ValueError(f"rerun metric differs: {key}")
        elif value != b[key]:
            raise ValueError(f"rerun metric diagnostic differs: {key}")
    for name in TABLE_SCHEMAS:
        compare_frames(
            spark.read.parquet(expected["outputs"][name]["uri"]),
            spark.read.parquet(actual["outputs"][name]["uri"]),
            name,
        )
    return {
        "status": "passed",
        "expected": file_reference(expected_path),
        "actual": file_reference(actual_path),
        "metric_absolute_tolerance": 1e-6,
        "all_seven_tables_semantically_equal": True,
        "differences": [],
        "same_run_control": (expected["run_id"], expected["attempt_id"])
        == (actual["run_id"], actual["attempt_id"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("expected", "actual", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    spark = create_local_spark("item-knn-rerun-comparator")
    try:
        spark.sparkContext.setLogLevel("WARN")
        write_json(args.output, compare(spark, args.expected, args.actual))
        print("PASS: ItemKNN rerun comparison")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
