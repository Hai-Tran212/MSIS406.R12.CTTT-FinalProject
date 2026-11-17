"""Compare blockwise exact ranking with the existing Cartesian reference."""

from copy import deepcopy
import math

from pyspark.sql import functions as F
import pytest

from models import als
from models.ranking import evaluate_ranking, validate_predictions
from models.scoring import recommend_als_blockwise, validate_block_config


@pytest.fixture(scope="module")
def model(prepared):
    frames, _ = prepared
    config = als.load_als_config("configs/als.yaml")
    return als.fit_als(frames["train_interactions"], frames["item_mapping"], config)


def persistent_ids(spark):
    return set(spark.sparkContext._jsc.getPersistentRDDs().keys())


@pytest.mark.parametrize("user_size,item_size,k", [(1, 2, 1), (2, 2, 10), (10, 10, 2)])
def test_matches_reference_for_block_sizes_shuffle_and_effective_k(
    spark, model, prepared, user_size, item_size, k
):
    frames, counts = prepared
    users = frames["user_mapping"].select("user_idx").repartition(2)
    catalog = frames["item_mapping"].repartition(2)
    expected, expected_diagnostics = als.recommend_als(model, users, catalog, k, 100)
    expected = expected.orderBy("user_idx").collect()
    before = persistent_ids(spark)
    with recommend_als_blockwise(
        model,
        users,
        catalog,
        k,
        100,
        user_block_size=user_size,
        item_block_size=item_size,
    ) as (predictions, diagnostics, stats):
        validate_predictions(predictions, catalog, k)
        actual = predictions.orderBy("user_idx").collect()
        assert diagnostics == expected_diagnostics
        assert stats["blocks_scored"] == math.ceil(3 / user_size) * math.ceil(
            3 / item_size
        )
        assert stats["max_block_pairs"] <= user_size * item_size
        assert stats["retained_topk_rows"] == counts["train_users"] * min(k, 3)
        for left, right in zip(expected, actual):
            assert left.user_idx == right.user_idx
            assert [r.item_idx for r in left.recommendations] == [
                r.item_idx for r in right.recommendations
            ]
            assert [r.score for r in left.recommendations] == pytest.approx(
                [r.score for r in right.recommendations], rel=1e-7, abs=1e-8
            )
        assert len(actual) == len(expected)
    assert persistent_ids(spark) == before


def test_ties_cross_item_blocks_use_raw_ids_and_transform_stays_bounded(
    model, prepared, monkeypatch
):
    frames, _ = prepared
    catalog = frames["item_mapping"].withColumn(
        "product_id",
        F.when(F.col("item_idx") == 0, F.lit(9000000000))
        .when(F.col("item_idx") == 1, F.lit(300))
        .otherwise(F.lit(100)),
    )
    observed = []

    def tied_scores(pairs):
        observed.append(pairs.count())
        return pairs.withColumn("prediction", F.lit(1.0))

    monkeypatch.setattr(model, "transform", tied_scores)
    with recommend_als_blockwise(
        model,
        frames["user_mapping"].select("user_idx"),
        catalog,
        1,
        100,
        user_block_size=2,
        item_block_size=1,
    ) as (predictions, _, _):
        assert all(
            row.recommendations[0].item_idx == 2 for row in predictions.collect()
        )
    assert sum(observed) == 9
    assert max(observed) == 2  # The full nine-pair table never reaches transform.


@pytest.mark.parametrize("cold_only", [False, True])
def test_cold_users_keep_zero_metrics_including_empty_output(
    spark, model, prepared, cold_only
):
    users = spark.createDataFrame([(0,), (99,)], "user_idx int")
    labels = spark.createDataFrame(
        [(0, [0]), (99, [1])], "user_idx int, relevant array<int>"
    )
    if cold_only:
        users, labels = users.filter("user_idx = 99"), labels.filter("user_idx = 99")
    with recommend_als_blockwise(
        model,
        users,
        prepared[0]["item_mapping"],
        10,
        100,
        user_block_size=1,
        item_block_size=2,
    ) as (predictions, diagnostics, _):
        _, report = evaluate_ranking(
            predictions, labels, users, prepared[0]["item_mapping"], 10
        )
        assert (
            diagnostics["cold_generation_users"]
            == report["missing_prediction_users"]
            == 1
        )
        assert report["evaluation_users"] == (1 if cold_only else 2)
        assert report["recall_at_k"] == (0.0 if cold_only else 0.5)
        assert report["generated_users"] == (0 if cold_only else 1)


@pytest.mark.parametrize("bad_score", [None, float("inf")])
def test_later_invalid_score_releases_already_materialized_state(
    spark, model, prepared, monkeypatch, bad_score
):
    before = persistent_ids(spark)
    monkeypatch.setattr(
        model,
        "transform",
        lambda pairs: pairs.withColumn(
            "prediction",
            F.when(F.col("item_idx") == 2, F.lit(bad_score).cast("double")).otherwise(
                1.0
            ),
        ),
    )
    with pytest.raises(ValueError, match="non-finite scores for known"):
        with recommend_als_blockwise(
            model,
            prepared[0]["evaluation_users"],
            prepared[0]["item_mapping"],
            1,
            100,
            user_block_size=2,
            item_block_size=2,
        ):
            pytest.fail("invalid block must fail before yielding predictions")
    assert persistent_ids(spark) == before


def test_total_work_guard_still_precedes_transform(model, prepared, monkeypatch):
    monkeypatch.setattr(
        model, "transform", lambda _: pytest.fail("must reject before scoring")
    )
    with pytest.raises(ValueError, match="before cross join"):
        with recommend_als_blockwise(
            model,
            prepared[0]["evaluation_users"],
            prepared[0]["item_mapping"],
            10,
            1,
            user_block_size=1,
            item_block_size=1,
        ):
            pytest.fail("over-budget input must not yield")


def test_consumer_failure_releases_state(spark, model, prepared):
    before = persistent_ids(spark)
    with pytest.raises(RuntimeError, match="consumer failed"):
        with recommend_als_blockwise(
            model,
            prepared[0]["evaluation_users"],
            prepared[0]["item_mapping"],
            10,
            100,
            user_block_size=10,
            item_block_size=10,
        ) as (predictions, _, _):
            assert predictions.count() == 2
            raise RuntimeError("consumer failed")
    assert persistent_ids(spark) == before


@pytest.mark.parametrize("key", ["user_block_size", "item_block_size"])
@pytest.mark.parametrize("value", [0, -1, True, 1.5, 2**31])
def test_invalid_block_bounds_fail_before_spark(key, value):
    settings = {
        "strategy": "blockwise_exact",
        "user_block_size": 2,
        "item_block_size": 3,
    }
    settings[key] = value
    with pytest.raises(ValueError, match="positive signed-int"):
        validate_block_config(settings)


def test_legacy_config_is_supported_but_unknown_strategy_is_rejected():
    config = als.load_als_config("configs/als.yaml")
    legacy = deepcopy(config)
    del legacy["scoring"]
    als.validate_als_config(legacy)
    config["scoring"]["strategy"] = "approximate"
    with pytest.raises(ValueError, match="unsupported ALS scoring"):
        als.validate_als_config(config)


def test_dynamic_allocation_rejected_before_scoring(
    spark, model, prepared, monkeypatch
):
    class DynamicConfig:
        def get(self, *_):
            return "true"

    monkeypatch.setattr(spark.sparkContext, "getConf", lambda: DynamicConfig())
    with pytest.raises(ValueError, match="dynamic allocation disabled"):
        with recommend_als_blockwise(
            model,
            prepared[0]["evaluation_users"],
            prepared[0]["item_mapping"],
            10,
            100,
            user_block_size=2,
            item_block_size=2,
        ):
            pytest.fail("dynamic allocation cannot use local checkpoints")
