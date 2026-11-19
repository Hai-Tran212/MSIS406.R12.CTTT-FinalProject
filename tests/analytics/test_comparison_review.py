import pytest

from review_m3_comparison import (
    compare_metric_scopes,
    coverage_for_users,
    validate_prediction_rows,
)


def metric_scope():
    scope = {
        "k_requested": 10,
        "k_effective": 10,
        "candidate_items": 100,
        "generated_users": 4,
        "evaluation_users": 2,
        "missing_prediction_users": 0,
        "map_at_k": 0.5,
        "recall_at_k": 0.75,
        "catalog_coverage_at_k": 0.1,
    }
    return {"als": dict(scope), "popularity": dict(scope)}


def recommendations():
    return [
        {
            "user_idx": 1,
            "recommendations": [
                {"item_idx": 10, "score": 0.9},
                {"item_idx": 11, "score": 0.8},
            ],
        }
    ]


def test_prediction_validation_returns_bounded_scope():
    result = validate_prediction_rows(recommendations(), "als", 2)

    assert result["users"] == 1
    assert result["unique_recommended_items"] == 2
    assert result["user_ids"] == [1]


def test_prediction_validation_rejects_duplicate_items():
    rows = recommendations()
    rows[0]["recommendations"][1]["item_idx"] = 10

    with pytest.raises(ValueError, match="not distinct"):
        validate_prediction_rows(rows, "als", 2)


def test_metric_scope_requires_same_population():
    metrics = metric_scope()
    metrics["popularity"]["evaluation_users"] = 3

    with pytest.raises(ValueError, match="evaluation_users"):
        compare_metric_scopes(metrics)


def test_metric_scope_accepts_same_population():
    compare_metric_scopes(metric_scope())


def test_metric_scope_allows_model_specific_missing_predictions():
    metrics = metric_scope()
    metrics["als"]["generated_users"] = 3
    metrics["als"]["missing_prediction_users"] = 1
    metrics["popularity"]["generated_users"] = 2
    metrics["popularity"]["missing_prediction_users"] = 2

    compare_metric_scopes(metrics)


def test_coverage_uses_only_frozen_evaluation_users():
    rows = recommendations() + [
        {
            "user_idx": 2,
            "recommendations": [
                {"item_idx": 12, "score": 0.7},
                {"item_idx": 13, "score": 0.6},
            ],
        }
    ]

    assert coverage_for_users(rows, {1}) == 2
