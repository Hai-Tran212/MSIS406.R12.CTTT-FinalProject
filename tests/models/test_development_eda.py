"""Independent boundary cases for event-weighted development EDA."""

from datetime import date, datetime

import pytest

from profile_development_silver import profile


def test_window_boundary_price_bins_and_user_overlap(spark, context):
    protocol, _ = context
    rows = [
        ("2019-10-31", 1, 101, "view", 0.0),
        ("2019-11-01", 1, 101, "purchase", 10.0),
        ("2019-10-01", 2, 102, "cart", 1.0),
        ("2019-11-14", 3, 103, "view", 2000.0),
        ("2019-10-01", 4, 104, "view", 50.0),
    ]
    events = spark.createDataFrame(
        [
            (
                datetime.fromisoformat(day),
                date.fromisoformat(day),
                user,
                item,
                kind,
                10,
                "unknown",
                price,
            )
            for day, user, item, kind, price in rows
        ],
        "event_time timestamp, event_date date, user_id long, product_id long, "
        "event_type string, category_id long, category_code string, price double",
    ).cache()
    try:
        result = profile(events, protocol)
    finally:
        events.unpersist()
    assert result["totals"]["events"] == 5
    assert result["totals"]["users"] == 4
    assert result["user_window_overlap"] == {
        "both_windows": 1,
        "train_only": 2,
        "holdout_only": 1,
    }
    assert {row["window"]: row["events"] for row in result["windows"]} == {
        "train": 3,
        "holdout": 2,
    }
    assert result["user_activity_histogram"] == [
        {"events_per_user": 1, "users": 3},
        {"events_per_user": 2, "users": 1},
    ]
    assert result["prices"]["all"]["mean"] == pytest.approx(412.2)
    assert result["prices"]["all"]["quantiles"]["p50"] == 10
    assert [row["events"] for row in result["price_bands"]] == [
        1,
        1,
        1,
        1,
        0,
        0,
        0,
        0,
        1,
    ]
    assert result["user_activity"]["top_one_percent_event_share"] == pytest.approx(0.4)
