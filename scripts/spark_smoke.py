"""Verify the pinned runtime, Python workers and local Parquet I/O."""

import json
import platform
import tempfile
from pathlib import Path

from common.spark import create_local_spark


def main() -> None:
    lock = json.loads(Path("configs/toolchain.lock.json").read_text())
    spark = create_local_spark("team-setup-smoke")
    spark.sparkContext.setLogLevel("WARN")
    try:
        java = spark.sparkContext._jvm.java.lang.System.getProperty("java.version")
        observed = {
            "python": platform.python_version(),
            "java": java,
            "pyspark": spark.version,
        }
        for name, value in observed.items():
            if value != lock[name]:
                raise RuntimeError(f"{name}: expected {lock[name]}, got {value}")
        if spark.range(10).count() != 10:
            raise RuntimeError("Spark range/count failed")
        total = spark.sparkContext.parallelize(range(10), 2).map(lambda x: x + 1).sum()
        if total != 55:
            raise RuntimeError("Python worker failed")
        with tempfile.TemporaryDirectory(prefix="bigdata-smoke-") as directory:
            output = str(Path(directory) / "events.parquet")
            spark.range(10).write.parquet(output)
            if spark.read.parquet(output).count() != 10:
                raise RuntimeError("Parquet round trip failed")
        print(
            json.dumps(
                {"status": "PASS", **observed, "rows": 10, "worker_sum": total},
                indent=2,
            )
        )
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
