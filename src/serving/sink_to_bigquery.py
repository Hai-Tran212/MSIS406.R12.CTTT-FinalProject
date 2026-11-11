from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable


def write_bigquery(
    df: Iterable[dict[str, Any]] | Any,
    table: str,
    temporary_bucket: str | None = None,
    output_dir: str | None = None,
    write_mode: str = "overwrite",
):
    """Write M3 Gold analytics output.

    When the project has not yet selected a BigQuery route or the required cloud
    credentials/config are missing, we fall back to a local JSONL artifact so the
    analytics contract can still be validated without pushing to GCP.
    """
    rows = df.to_dict(orient="records") if hasattr(df, "to_dict") else list(df)
    output_path = Path(output_dir or "artifacts/gold") / f"{table}.jsonl"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if temporary_bucket is None or not str(temporary_bucket).strip():
        mode = "w" if write_mode != "append" else "a"
        with output_path.open(mode, encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, sort_keys=True) + "\n")
        return {
            "table": table,
            "mode": "local_jsonl_fallback",
            "output_path": str(output_path),
            "write_mode": write_mode,
        }

    raise RuntimeError(
        "BigQuery route is not configured yet. Set the project config, bucket, "
        "and accepted BigQuery load route before writing to BigQuery."
    )
