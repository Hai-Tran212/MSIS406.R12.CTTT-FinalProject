"""Separate persisted ItemKNN reconstruction and evaluation; create-only receipt."""

import argparse
from pathlib import Path

from common.spark import create_local_spark
from common.storage import file_reference, read_json, write_json
from models.artifacts import check_manifest_access
from models.run_item_knn import read_back, validate_item_knn_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    check_manifest_access({"manifest": args.manifest, "output": args.output}, "local")
    if Path(args.output).exists():
        raise FileExistsError("use a new read-back output")
    manifest = read_json(args.manifest)
    validate_item_knn_manifest(manifest)
    spark = create_local_spark("item-knn-persisted-readback")
    try:
        spark.sparkContext.setLogLevel("WARN")
        report = read_back(spark, manifest)
        write_json(
            args.output,
            {
                "status": "passed",
                "manifest": file_reference(args.manifest),
                "metrics_recomputed_from_persisted_predictions": report,
                "all_per_user_metrics_match": True,
                "training_statistics_recomputed_for_validation": True,
                "predictions_recreated_from_persisted_statistics": True,
                "new_producer_run": False,
            },
        )
        print("PASS: persisted ItemKNN statistics, predictions and metrics read back")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
