from __future__ import annotations

from datetime import date


def validate_analytics_config(config: dict) -> None:
    """Validate the small, shared contract needed before analytics execution."""
    if not config.get("version") or not config["version"].startswith("m3.contract."):
        raise ValueError("analytics contract version is missing or invalid")
    if config.get("status") not in {"pending_m1_review", "approved"}:
        raise ValueError("analytics contract status is invalid")

    window = config.get("study_window", {})
    start = date.fromisoformat(window["start"])
    end = date.fromisoformat(window["end_exclusive"])
    reference = date.fromisoformat(config["reference_date"])
    if not start < end <= reference:
        raise ValueError("analytics dates are not ordered")

    thresholds = config.get("rfm_thresholds", {})
    expected = {
        "recency_max_days_for_scores_5_to_2": 4,
        "frequency_min_for_scores_2_to_5": 4,
        "monetary_min_for_scores_2_to_5": 4,
    }
    for name, length in expected.items():
        values = thresholds.get(name)
        if not isinstance(values, list) or len(values) != length:
            raise ValueError(f"{name} must contain four thresholds")
        if values != sorted(values):
            raise ValueError(f"{name} must be ascending")

    funnel = config.get("funnel", {})
    if funnel.get("grain") != ["event_date", "category_code"]:
        raise ValueError("funnel grain must be event_date, category_code")
    if funnel.get("zero_denominator_policy") != "null":
        raise ValueError("funnel zero denominator policy must be null")
