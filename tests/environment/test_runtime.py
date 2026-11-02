"""Checks shared Spark behavior that future role modules depend on."""

from pathlib import Path

import pytest
import yaml
from pyspark.sql import functions as F

from common.spark import create_local_spark


@pytest.fixture(scope="module")
def spark():
    session = create_local_spark("shared-runtime-contract")
    session.sparkContext.setLogLevel("WARN")
    yield session
    session.stop()


def test_utc_timestamp_and_invalid_input(spark):
    frame = spark.createDataFrame(
        [("2019-10-01 00:00:00 UTC",), ("bad-date",)], ["raw_time"]
    )
    rows = frame.select(
        F.try_to_timestamp("raw_time", F.lit("yyyy-MM-dd HH:mm:ss z")).alias("ts")
    ).collect()
    assert spark.conf.get("spark.sql.session.timeZone") == "UTC"
    assert str(rows[0].ts) == "2019-10-01 00:00:00"
    assert rows[1].ts is None


def test_ml_dependency_is_available_to_python_worker(spark):
    def numpy_sum(values):
        import numpy as np

        return int(np.array(values).sum())

    result = spark.sparkContext.parallelize([[1, 2, 3]], 1).map(numpy_sum).collect()
    assert result == [6]


def test_shared_config_is_readable():
    config = yaml.safe_load(Path("configs/project.yaml").read_text(encoding="utf-8"))
    assert config["project"]["timezone"] == "UTC"
    assert config["dataset"]["months"] == ["2019-10", "2019-11"]
    for path in config["paths"].values():
        assert not Path(path).is_absolute()
        assert Path(path).is_dir()
