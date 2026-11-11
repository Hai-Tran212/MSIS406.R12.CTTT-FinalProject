"""Run M3 analytics from one accepted local Silver manifest."""

import argparse
import json
from pathlib import Path
import sys

import yaml

from analytics.contract import validate_analytics_config
from analytics.rfm import compute_rfm_summary
from common.data_contract import load_contract
from common.manifest import validate_local_files
from common.spark import create_local_spark
from processing.bronze_to_silver import validate_outputs
from serving.sink_to_bigquery import write_bigquery


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def validate_readback(rfm_rows, funnel_rows):
    user_ids = [row["user_id"] for row in rfm_rows]
    if len(user_ids) != len(set(user_ids)):
        raise ValueError("RFM read-back contains duplicate users")
    grains = [(row["event_date"], row["category_code"]) for row in funnel_rows]
    if len(grains) != len(set(grains)):
        raise ValueError("funnel read-back contains duplicate grains")
    return {"rfm_users": len(user_ids), "funnel_rows": len(funnel_rows)}


def run_analytics(manifest_path, output_root, config_path, run_id, attempt_id):
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_local_files(manifest)
    if manifest.get("stage") != "bronze_to_silver":
        raise ValueError("analytics input must be a completed Silver manifest")
    if manifest.get("run_id") != run_id or manifest.get("attempt_id") != attempt_id:
        raise ValueError("analytics run identity differs from the Silver manifest")

    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    validate_analytics_config(config)
    spark = create_local_spark(f"m3-analytics-{run_id}")
    try:
        root = manifest["output_uri"]
        silver = spark.read.parquet(f"{root}/silver")
        quarantine = spark.read.parquet(f"{root}/quarantine")
        validate_outputs(
            silver,
            quarantine,
            manifest["counts"],
            load_contract(manifest["config"]["uri"]),
        )
        rows = [row.asDict(recursive=True) for row in silver.collect()]
    finally:
        spark.stop()

    result = compute_rfm_summary(
        rows,
        reference_date=config["reference_date"],
        study_window=config["study_window"],
        thresholds=config["rfm_thresholds"],
        missing_category_code=config["funnel"]["missing_category_code"],
        contract_version=config["version"],
        source_manifest_id=manifest_path.as_posix(),
        run_id=run_id,
    )
    stage_dir = (
        Path(output_root)
        / f"run_id={run_id}"
        / "stage=analytics"
        / (f"attempt_id={attempt_id}")
    )
    rfm_ref = write_bigquery(
        result["rfm"],
        f"user_rfm_{config['version']}_{run_id}",
        output_dir=stage_dir.as_posix(),
    )
    funnel_ref = write_bigquery(
        result["funnel"],
        f"daily_funnel_{config['version']}_{run_id}",
        output_dir=stage_dir.as_posix(),
    )
    readback = validate_readback(
        read_jsonl(rfm_ref["output_path"]), read_jsonl(funnel_ref["output_path"])
    )
    receipt = {
        "status": "completed",
        "stage": "analytics",
        "run_id": run_id,
        "attempt_id": attempt_id,
        "contract_version": config["version"],
        "input_manifest": manifest_path.as_posix(),
        "outputs": {"rfm": rfm_ref, "funnel": funnel_ref},
        "counts": readback,
        "study_window": config["study_window"],
    }
    stage_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = stage_dir / "manifest.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    args = parser.parse_args(argv)
    try:
        receipt = run_analytics(
            args.manifest, args.output, args.config, args.run_id, args.attempt_id
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Analytics failed: {exc}", file=sys.stderr)
        return 1
    manifest = (
        f"{args.output}/run_id={args.run_id}/stage=analytics/"
        f"attempt_id={args.attempt_id}/manifest.json"
    )
    print(f"PASS: {receipt['counts']}; manifest={manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
