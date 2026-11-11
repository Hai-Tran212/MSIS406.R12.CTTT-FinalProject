"""Consistent local Spark configuration; cloud stages choose their own master."""

import os
import sys
from pathlib import Path

from pyspark.sql import SparkSession


def create_stage_spark(app_name: str) -> SparkSession:
    """Respect spark-submit's cloud master; Compose explicitly sets local master."""
    builder = SparkSession.builder.appName(app_name).config(
        "spark.sql.session.timeZone", "UTC"
    )
    if os.environ.get("SPARK_MASTER"):
        builder = builder.master(os.environ["SPARK_MASTER"])
    if os.environ.get("SPARK_SHUFFLE_PARTITIONS"):
        builder = builder.config(
            "spark.sql.shuffle.partitions", os.environ["SPARK_SHUFFLE_PARTITIONS"]
        )
    return builder.getOrCreate()


def create_local_spark(app_name: str) -> SparkSession:
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)
    source_root = str(Path(__file__).resolve().parents[1])
    current_pythonpath = os.environ.get("PYTHONPATH", "")
    if source_root not in current_pythonpath.split(os.pathsep):
        os.environ["PYTHONPATH"] = os.pathsep.join(
            part for part in (source_root, current_pythonpath) if part
        )
    return (
        SparkSession.builder.appName(app_name)
        .master(os.environ.get("SPARK_MASTER", "local[2]"))
        .config("spark.driver.memory", os.environ.get("SPARK_DRIVER_MEMORY", "1g"))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .config(
            "spark.sql.shuffle.partitions",
            os.environ.get("SPARK_SHUFFLE_PARTITIONS", "4"),
        )
        .getOrCreate()
    )
