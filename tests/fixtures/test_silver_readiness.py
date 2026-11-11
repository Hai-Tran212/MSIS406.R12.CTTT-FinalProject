from pathlib import Path

from analytics.silver_readiness import validate_silver_ready
from serving.sink_to_bigquery import write_bigquery


def test_silver_readiness_fails_cleanly_when_sample_not_published(tmp_path):
    result = validate_silver_ready(sample_dir=tmp_path)

    assert result[0] is False
    assert "not yet published" in result[1].lower()


def test_bigquery_output_uses_local_fallback_when_no_cloud_route(tmp_path):
    rows = [{"user_id": 1, "rfm_score": "521"}, {"user_id": 2, "rfm_score": "224"}]

    result = write_bigquery(rows, table="gold_user_rfm", output_dir=str(tmp_path))

    assert result["mode"] == "local_jsonl_fallback"
    assert Path(result["output_path"]).exists()


def test_silver_readiness_checks_csv_columns(tmp_path):
    (tmp_path / "silver.csv").write_text("event_time,event_type\n", encoding="utf-8")

    result = validate_silver_ready(sample_dir=tmp_path)

    assert result[0] is False
    assert "missing required columns" in result[1].lower()
