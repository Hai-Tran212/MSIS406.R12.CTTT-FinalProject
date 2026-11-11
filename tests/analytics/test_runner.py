import pytest

from run_analytics import validate_readback


def test_validate_readback_accepts_unique_rfm_and_funnel_rows():
    result = validate_readback(
        [{"user_id": 1}, {"user_id": 2}],
        [{"event_date": "2019-10-01", "category_code": "a"}],
    )
    assert result == {"rfm_users": 2, "funnel_rows": 1}


def test_validate_readback_rejects_duplicate_user():
    with pytest.raises(ValueError, match="duplicate users"):
        validate_readback([{"user_id": 1}, {"user_id": 1}], [])


def test_validate_readback_rejects_duplicate_grain():
    rows = [
        {"event_date": "2019-10-01", "category_code": "a"},
        {"event_date": "2019-10-01", "category_code": "a"},
    ]
    with pytest.raises(ValueError, match="duplicate grains"):
        validate_readback([], rows)
