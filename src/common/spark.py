"""Consistent local Spark configuration; cloud stages choose their own master."""

import os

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
