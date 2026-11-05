"""Tiny Dataproc GCS job; lifecycle/cleanup evidence is recorded by the operator."""

import argparse
from pathlib import Path
import sys

import yaml
from pyspark import SparkFiles
import common.spark

# These imports must resolve from --py-files, not a submitter-local checkout.
from common.spark import create_stage_spark
from common.storage import attempt_path, file_reference, reserve_attempt, write_json


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    args = parser.parse_args(argv)
    spark = None
    try:
        cloud = args.input.startswith("gs://")
        if cloud != args.output.startswith("gs://"):
            raise ValueError("input and output must both be local or both GCS")
        spark = create_stage_spark("phase2-gcs-smoke")
        spark.sparkContext.setLogLevel("WARN")
        config_path = args.config
        if not config_path.is_file():
            config_path = Path(SparkFiles.get(args.config.name))
        config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
        if config["project"]["timezone"] != "UTC":
            raise ValueError("distributed config must select UTC")
        output = attempt_path(args.output, args.run_id, "cloud_smoke", args.attempt_id)
        reserve_attempt(output)
        # Input must be the tiny raw ETL sample, never the full 14.7 GB source.
        sample = (
            spark.read.option("header", True)
            .option("multiLine", True)
            .csv(args.input)
            .limit(10)
        )
        count = sample.count()
        if count < 1:
            raise ValueError("empty smoke input")
        sample.write.mode("errorifexists").parquet(output + "/events")
        if spark.read.parquet(output + "/events").count() != count:
            raise ValueError("GCS Parquet read-back failed")

        # Prove the packaged internal module is available to an executor as well.
        def worker_check(_):
            from common.storage import attempt_path

            return attempt_path("x", "smoke", "worker", "01")

        if spark.sparkContext.parallelize([1], 1).map(worker_check).collect() != [
            "x/run_id=smoke/stage=worker/attempt_id=01"
        ]:
            raise ValueError("internal package worker import failed")
        write_json(
            output + "/job_result.json",
            {
                "status": (
                    "job_completed_cleanup_pending"
                    if cloud
                    else "local_rehearsal_passed"
                ),
                "run_id": args.run_id,
                "attempt_id": args.attempt_id,
                "input": args.input,
                "output": output,
                "config": file_reference(config_path.as_posix()),
                "module_origin": common.spark.__file__,
                "rows": count,
                "spark": spark.version,
                "python": sys.version.split()[0],
                "java": spark.sparkContext._jvm.java.lang.System.getProperty(
                    "java.version"
                ),
                "package_driver_and_worker_import": "passed",
            },
        )
        return 0
    except Exception as exc:
        print(f"Cloud smoke failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(main())
