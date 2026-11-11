from __future__ import annotations

import csv
from pathlib import Path


REQUIRED_SILVER_COLUMNS = {
    "event_time",
    "event_type",
    "product_id",
    "category_id",
    "category_code",
    "brand",
    "price",
    "user_id",
    "user_session",
    "source_user_session",
    "event_date",
    "event_fingerprint",
}


def validate_silver_ready(
    sample_dir: str | Path = "data/samples",
    required_columns: set[str] | None = None,
) -> tuple[bool, str]:
    """Return whether a Silver sample matches the consumer contract.

    This is a gate used by downstream consumers before they run real-data validation.
    If no accepted Silver artifact exists, the function returns a clear failure status
    instead of silently assuming data readiness.
    """
    target_dir = Path(sample_dir)
    files = list(target_dir.glob("*.parquet")) + list(target_dir.glob("*.csv"))

    if not files:
        return (
            False,
            "Silver sample is not yet published; downstream validation is blocked "
            "until the accepted Silver artifact is available.",
        )

    columns = required_columns or REQUIRED_SILVER_COLUMNS
    csv_files = [path for path in files if path.suffix.lower() == ".csv"]
    if csv_files:
        with csv_files[0].open("r", encoding="utf-8-sig", newline="") as handle:
            actual = set(next(csv.reader(handle), []))
        missing = sorted(columns - actual)
        if missing:
            return (
                False,
                "Silver sample is missing required columns: " f"{', '.join(missing)}.",
            )
    elif any(path.suffix.lower() == ".parquet" for path in files):
        return False, "Parquet Silver validation requires the pinned Spark runtime."
    return True, (
        f"Silver artifact is available ({len(files)} candidate file(s)); "
        f"required columns checked against {len(columns)} contract fields."
    )


def validate_silver_readiness(
    sample_dir: str | Path = "data/samples",
    required_columns: set[str] | None = None,
) -> tuple[bool, str]:
    return validate_silver_ready(
        sample_dir=sample_dir, required_columns=required_columns
    )
