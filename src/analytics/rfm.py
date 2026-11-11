from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Iterable

DEFAULT_STUDY_WINDOW_START = "2019-10-01"
DEFAULT_STUDY_WINDOW_END = "2019-12-01"
DEFAULT_THRESHOLDS = {
    "recency_max_days_for_scores_5_to_2": [7, 14, 21, 30],
    "frequency_min_for_scores_2_to_5": [1, 3, 6, 10],
    "monetary_min_for_scores_2_to_5": [10, 50, 150, 300],
}


def _as_date(value: str | date | datetime) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date()


def _lower_is_better(value: float, thresholds: list[float]) -> int:
    for score, threshold in zip(range(5, 1, -1), thresholds):
        if value <= threshold:
            return score
    return 1


def _higher_is_better(value: float, thresholds: list[float]) -> int:
    score = 1
    for candidate, threshold in zip(range(2, 6), thresholds):
        if value >= threshold:
            score = candidate
    return score


def compute_rfm_summary(
    rows: Iterable[dict],
    reference_date: str,
    study_window: dict | None = None,
    study_window_start: str = DEFAULT_STUDY_WINDOW_START,
    study_window_end: str = DEFAULT_STUDY_WINDOW_END,
    thresholds: dict[str, list[float]] | None = None,
    missing_category_code: str = "__unknown__",
    contract_version: str = "m3.contract.v1",
    source_manifest_id: str | None = None,
    run_id: str | None = None,
):
    """Compute deterministic RFM and event-ratio funnel results from Silver rows."""
    if study_window is not None:
        study_window_start = str(study_window.get("start", study_window_start))
        study_window_end = str(study_window.get("end_exclusive", study_window_end))
    thresholds = thresholds or DEFAULT_THRESHOLDS
    start, end = _as_date(study_window_start), _as_date(study_window_end)
    reference = _as_date(reference_date)
    if start >= end or reference < start:
        raise ValueError("invalid analytics study window or reference date")

    scoped_rows = [row for row in rows if start <= _as_date(row["event_date"]) < end]
    purchases_by_user: dict[int, list[dict]] = defaultdict(list)
    for row in scoped_rows:
        if row.get("event_type") == "purchase":
            purchases_by_user[int(row["user_id"])].append(row)

    rfm_rows = []
    for user_id in sorted(purchases_by_user):
        purchases = purchases_by_user[user_id]
        last_purchase = max(purchases, key=lambda item: _as_date(item["event_time"]))
        recency_days = (reference - _as_date(last_purchase["event_time"])).days
        if recency_days < 0:
            raise ValueError("purchase event occurs after reference date")
        frequency = len({str(item["user_session"]) for item in purchases})
        monetary = sum(float(item["price"]) for item in purchases)
        r_score = _lower_is_better(
            recency_days, thresholds["recency_max_days_for_scores_5_to_2"]
        )
        f_score = _higher_is_better(
            frequency, thresholds["frequency_min_for_scores_2_to_5"]
        )
        m_score = _higher_is_better(
            monetary, thresholds["monetary_min_for_scores_2_to_5"]
        )
        rfm_rows.append(
            {
                "user_id": user_id,
                "recency_days": recency_days,
                "frequency": frequency,
                "monetary": round(monetary, 2),
                "r_score": r_score,
                "f_score": f_score,
                "m_score": m_score,
                "rfm_score": f"{r_score}{f_score}{m_score}",
            }
        )

    grouped: dict[tuple[str, str], dict[str, int]] = defaultdict(
        lambda: {"view": 0, "cart": 0, "purchase": 0}
    )
    for row in scoped_rows:
        category = str(row.get("category_code") or missing_category_code)
        key = (_as_date(row["event_date"]).isoformat(), category)
        if row.get("event_type") in grouped[key]:
            grouped[key][row["event_type"]] += 1

    funnel = []
    for (event_date, category_code), values in sorted(grouped.items()):
        views, carts, purchases = (
            values["view"],
            values["cart"],
            values["purchase"],
        )
        if views == 0:
            continue
        funnel.append(
            {
                "event_date": event_date,
                "category_code": category_code,
                "views": views,
                "carts": carts,
                "purchases": purchases,
                "view_to_cart_rate": carts / views,
                "cart_to_purchase_rate": purchases / carts if carts else None,
            }
        )

    return {
        "metadata": {
            "contract_version": contract_version,
            "source_manifest_id": source_manifest_id,
            "run_id": run_id,
            "reference_date": reference_date,
            "study_window": {
                "start": study_window_start,
                "end_exclusive": study_window_end,
            },
            "thresholds": thresholds,
            "missing_category_code": missing_category_code,
        },
        "reference_date": reference_date,
        "study_window": {
            "start": study_window_start,
            "end_exclusive": study_window_end,
        },
        "rfm": rfm_rows,
        "funnel": funnel,
    }
