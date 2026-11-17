"""Inspect a bounded local Silver snapshot before fitting any model.

Intuition: valid Parquet is not sufficient; development needs warm purchase
labels, and scoring can be much larger than the observed interaction table.
Schema: one completed M1 Silver receipt plus protocol/config snapshots.
Pipeline: bound declared input -> select/hash development files -> validate and
prepare with the existing ML logic -> report population, mappings and limits.
The report is diagnostic; no ALS fit, cross join or preparation-table write occurs.
"""

import argparse
from pathlib import Path

from common.config import load_yaml
from common.data_contract import load_contract
from common.spark import create_local_spark
from common.storage import file_reference, read_json, write_json
from models.als import generation_scope, generation_user_count, load_als_config
from models.artifacts import artifact_path, check_execution, check_manifest_access
from models import als as als_module, preparation
from models.prepare_training_data import development_inputs
from models.protocol import load_protocol


def inspect_inputs(args):
    """Reject oversized or remote requests before Spark reads any data."""
    check_execution(args)
    for path in (args.als_config, args.serving_config):
        check_manifest_access(path, "local")
    if type(args.max_events) is not int or args.max_events < 1:
        raise ValueError("max_events must be positive")
    source = read_json(args.input_manifest)
    check_manifest_access(source, "local")
    if source["counts"]["silver_events"] > args.max_events:
        raise ValueError("declared Silver snapshot exceeds the requested event bound")
    protocol = load_protocol(args.config)
    als = load_als_config(args.als_config)
    if artifact_path(als["evaluation_protocol"]) != artifact_path(args.config):
        raise ValueError("readiness and ALS must reference the same protocol")
    root, selected, upstream = development_inputs(
        args.input, args.input_manifest, protocol
    )
    return source, protocol, als, root, selected, upstream


def assess(spark, args, inputs):
    """Return diagnostics, including zero-eligible-user cases, without training."""
    source, protocol, als, root, selected, upstream = inputs
    contract = load_contract(protocol["silver_contract"])
    serving = load_yaml(args.serving_config)
    events = spark.read.option("basePath", root.as_posix()).parquet(
        *[ref["uri"] for ref in selected]
    )
    selected_count = events.limit(args.max_events + 1).count()
    if selected_count > args.max_events:
        raise ValueError("actual development events exceed the requested bound")
    silver_files = {
        artifact_path(ref["uri"])
        for ref in source["output_checksums"]
        if artifact_path(ref["uri"]).is_relative_to(root)
    }
    if {
        artifact_path(ref["uri"]) for ref in selected
    } == silver_files and selected_count != source["counts"]["silver_events"]:
        raise ValueError("full selected Silver count differs from upstream receipt")
    with preparation.prepare_development(
        events, protocol, contract, require_evaluation_users=False
    ) as (frames, counts):
        mappings = {
            name: {"rows": frames[name].count(), "schema": dict(frames[name].dtypes)}
            for name in ("user_mapping", "item_mapping")
        }
        requested = generation_user_count(als, counts)
        pairs = requested * counts["train_items"]
        checks = {
            "eligible_evaluation_users": counts["evaluation_users"] > 0,
            "als_train_limit": counts["train_interactions"]
            <= als["limits"]["max_train_interactions"],
            "als_scoring_limit": pairs <= als["limits"]["max_scoring_pairs"],
            "all_train_users_serving_limit": counts["train_users"]
            <= serving["max_served_users"],
        }
        coverage = [
            row.asDict()
            for row in events.groupBy("event_date", "event_type")
            .count()
            .orderBy("event_date", "event_type")
            .collect()
        ]
        for row in coverage:
            row["event_date"] = row["event_date"].isoformat()
        # The metadata receipt itself and selected bytes must stay immutable.
        _, checked, current = development_inputs(
            args.input, args.input_manifest, protocol
        )
        if checked != selected or current != upstream:
            raise ValueError("Silver identity drift during readiness inspection")
        return {
            "status": "checked",
            "kind": "ml_readiness_not_training_receipt",
            "input_manifest": upstream,
            "input_sources": selected,
            "configurations": [
                file_reference(str(path))
                for path in (
                    args.config,
                    args.als_config,
                    args.serving_config,
                    protocol["silver_contract"],
                    protocol["shared_config"],
                )
            ],
            "declared_snapshot_counts": source["counts"],
            "counts": counts,
            "silver_schema": dict(events.dtypes),
            "mappings": mappings,
            "development_coverage": coverage,
            "requested_event_bound": args.max_events,
            "scoring_pairs": pairs,
            "generation_scope": generation_scope(als),
            "generation_users": requested,
            "all_train_scoring_pairs": counts["train_users"] * counts["train_items"],
            "coverage_user_scope": "evaluation_users",
            "k_requested": protocol["k"],
            "k_effective": min(protocol["k"], counts["train_items"]),
            "limits": {
                **als["limits"],
                "max_served_users": serving["max_served_users"],
            },
            "checks": checks,
            "blockers": [name for name, passed in checks.items() if not passed],
            "ready_for_current_als": all(
                checks[name]
                for name in (
                    "eligible_evaluation_users",
                    "als_train_limit",
                    "als_scoring_limit",
                )
            ),
            "ready_for_current_local_pipeline": (
                generation_scope(als) == "all_train_users" and all(checks.values())
            ),
            "model_trained": False,
            "final_test_data_read": False,
            "consumer_acceptance": "pending",
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-manifest", required=True)
    parser.add_argument("--config", default="configs/evaluation_protocol.yaml")
    parser.add_argument("--als-config", default="configs/als.yaml")
    parser.add_argument("--serving-config", default="configs/serving.yaml")
    parser.add_argument("--max-events", type=int, default=20000)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    spark = None
    try:
        check_manifest_access(args.output, "local")
        if Path(args.output).exists():
            raise FileExistsError("report exists; use a new attempt")
        inputs = inspect_inputs(args)
        spark = create_local_spark("bounded-silver-ml-readiness")
        spark.sparkContext.setLogLevel("WARN")
        report = assess(spark, args, inputs)
        report["inspection_code"] = [
            file_reference(str(path))
            for path in (
                Path(__file__),
                Path(preparation.__file__),
                Path(als_module.__file__),
            )
        ]
        report["runtime"] = {
            "spark": spark.version,
            "master": spark.sparkContext.master,
            "timezone": spark.conf.get("spark.sql.session.timeZone"),
        }
        write_json(args.output, report)
        print("PASS: readiness inspected; blockers=" + str(report["blockers"]))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"FAIL: readiness inspection: {exc}")
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
