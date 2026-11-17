"""Check the tiny ranking oracle against the project's pinned Spark runtime.

Intuition: missing recommendations must lower both implementations' mean scores.
Details: these are synthetic ranked lists, not trained predictions or real labels.
The second example separates AP@1's denominator from recall@1's denominator.
"""

import json
from pathlib import Path

from pyspark.mllib.evaluation import RankingMetrics
import pytest

from common.spark import create_local_spark


@pytest.fixture(scope="module")
def spark():
    session = create_local_spark("m02-synthetic-metric-reference")
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()


def test_expected_missing_prediction_metrics_match_spark(spark):
    expected = json.loads(
        Path("tests/fixtures/silver_ml_expected.json").read_text(encoding="utf-8")
    )["development_evaluation"]
    pairs = [
        (row["predicted"], row["relevant"]) for row in expected["paired_predictions"]
    ]
    metrics = RankingMetrics(spark.sparkContext.parallelize(pairs, 1))
    assert metrics.meanAveragePrecisionAt(10) == pytest.approx(
        expected["metrics"]["map_at_k"]
    )
    assert metrics.recallAt(10) == pytest.approx(expected["metrics"]["recall_at_k"])


def test_truncated_ap_and_recall_have_distinct_denominators(spark):
    pairs = [([0], [0, 2]), ([], [2])]
    metrics = RankingMetrics(spark.sparkContext.parallelize(pairs, 1))
    assert metrics.meanAveragePrecisionAt(1) == 0.5
    assert metrics.recallAt(1) == 0.25
