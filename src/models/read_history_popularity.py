"""Read back a persisted history baseline without training or modifying it."""

import argparse
from pathlib import Path

from common.spark import create_local_spark
from common.storage import file_reference, read_json, write_json
from models.artifacts import check_manifest_access
from models.run_history_popularity import read_back, validate_history_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    check_manifest_access({"manifest": args.manifest, "output": args.output}, "local")
    if Path(args.output).exists():
        raise FileExistsError("use a new read-back output")
    manifest = read_json(args.manifest)
    validate_history_manifest(manifest)
    spark = create_local_spark("history-popularity-persisted-readback")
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
                "model_refitted": False,
            },
        )
        print("PASS: persisted history/popularity predictions and metrics read back")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
