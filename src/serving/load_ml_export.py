"""Rehearse the M2-to-M3 handoff using verified local exports and MemoryStore.

Intuition: a completed export, not a hand-written recommendation list, is the
consumer boundary. K requested by the protocol differs from effective catalog K.
Schema: a serving_export receipt and two raw-ID Parquet tables; no training data.
Pipeline: check local scope/K/limits -> validate bytes and tables -> collect only
bounded rows -> load one version -> read back every document before activation.
The CLI activates only an ephemeral MemoryStore and writes a local audit report.
"""

import argparse
from pathlib import Path

from common.config import load_yaml
from common.spark import create_local_spark
from common.storage import file_reference, read_json, write_json
from models.artifacts import check_manifest_access
from models.export_serving import validate_serving_manifest
from models.serving_export import validate_serving_tables
from serving.schema import collection_name
from serving.store import (
    MemoryStore,
    activate_version,
    read_recommendations,
    write_version,
)


def load_integration_config(path):
    """Use the protocol's K without mutating M3's independent fixture config."""
    check_manifest_access(str(path), "local")
    settings = load_yaml(path, ("serving_config", "evaluation_protocol"))
    check_manifest_access(settings, "local")
    if settings.get("status") != "pending_consumer_review":
        raise ValueError("local integration remains pending consumer review")
    config = load_yaml(settings["serving_config"])
    protocol = load_yaml(settings["evaluation_protocol"])
    references = [file_reference(str(path))] + [
        file_reference(settings[name])
        for name in ("serving_config", "evaluation_protocol")
    ]
    return {
        **config,
        "k_requested": protocol["k"],
        "evaluation_protocol": references[-1],
    }, references


def load_export(spark, manifest_path, config, store):
    """Load a bounded local bundle; leave the active pointer untouched on failure.

    Output validators deliberately do not follow upstream/config references.
    Consumers retain the producer's identities without requiring training inputs.
    Version/fallback/schema checks precede conversion to Python dictionaries.
    """
    check_manifest_access(str(manifest_path), "local")
    reference = file_reference(str(manifest_path))
    manifest = read_json(str(manifest_path))
    check_manifest_access(manifest, "local")
    limit = config["max_served_users"]
    if type(limit) is not int or limit < 1:
        raise ValueError("max_served_users must be a positive integer")
    if type(config["k_requested"]) is not int or config["k_requested"] < 1:
        raise ValueError("k_requested must be a positive integer")
    if manifest["k_requested"] != config["k_requested"]:
        raise ValueError("export k_requested differs from serving config")
    if any(
        manifest["protocol"][key] != config["evaluation_protocol"][key]
        for key in ("sha256", "bytes")
    ):
        raise ValueError("export protocol differs from consumer config")
    served = manifest["counts"]["served_users"]
    if type(served) is not int or not 0 < served <= limit:
        raise ValueError("export served-user scope exceeds configured local limit")
    version = manifest["model_version"]
    collection = collection_name(config, version)
    if collection in store.collections:
        raise ValueError("model version already exists")
    validate_serving_manifest(manifest)
    tables = {}
    try:
        for name, output in manifest["outputs"].items():
            tables[name] = spark.read.parquet(output["uri"]).persist()
        counts = validate_serving_tables(
            tables,
            version,
            manifest["k_requested"],
            manifest["counts"]["candidate_items"],
        )
        if counts != {"served_users": served, "fallback_versions": 1}:
            raise ValueError("consumer table counts differ from export receipt")
        rows = [
            row.asDict(recursive=True)
            for row in tables["top_k_serving"]
            .orderBy("user_id")
            .limit(limit + 1)
            .collect()
        ]
        fallback_rows = tables["popularity_fallback"].limit(2).collect()
        if len(rows) != served or len(fallback_rows) != 1:
            raise ValueError("bounded materialized rows differ from export receipt")
        # Unwrap only after validating the fallback's version, K and ordering.
        popularity = fallback_rows[0].asDict(recursive=True)["recommendations"]
        validate_serving_manifest(manifest)
        if file_reference(str(manifest_path)) != reference:
            raise ValueError("export receipt changed during consumer read")
    finally:
        for frame in tables.values():
            frame.unpersist()

    try:
        result = write_version(store, rows, version, popularity, served, config)
        for row in rows:
            if store.get_document(collection, str(row["user_id"])) != row:
                raise ValueError("personalized document read-back differs")
        if store.get_document(collection, config["popularity_document_id"]) != {
            "model_version": version,
            "recommendations": popularity,
        }:
            raise ValueError("popularity document read-back differs")
    except Exception:
        # A write or read-back failure must never leave an activatable version.
        store.completed.pop(collection, None)
        raise
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--config", default="configs/serving_ml_local.yaml")
    parser.add_argument("--output", required=True, help="new local read-back report")
    args = parser.parse_args(argv)
    spark = None
    try:
        check_manifest_access(args.output, "local")
        if Path(args.output).exists():
            raise FileExistsError("report already exists; use a new attempt path")
        config, references = load_integration_config(args.config)
        check_manifest_access(args.manifest, "local")
        reference = file_reference(args.manifest)
        manifest = read_json(args.manifest)
        check_manifest_access(manifest, "local")
        spark = create_local_spark("m2-m3-local-consumer")
        spark.sparkContext.setLogLevel("WARN")
        store = MemoryStore()
        result = load_export(spark, args.manifest, config, store)
        if file_reference(args.manifest) != reference:
            raise ValueError("export receipt changed before local activation")
        if [file_reference(ref["uri"]) for ref in references] != references:
            raise ValueError("consumer config changed during rehearsal")
        activate_version(store, result.model_version, reference["sha256"], config)
        users = [
            key
            for key in store.collections[result.collection]
            if key != config["popularity_document_id"]
        ]
        for user in users:
            if read_recommendations(store, user, config)["source"] != "personalized":
                raise ValueError("known-user lookup did not return personalization")
        unknown = 1
        while str(unknown) in users:
            unknown += 1
        fallback = read_recommendations(store, str(unknown), config)
        if (
            fallback["source"] != "popularity_fallback"
            or fallback["model_version"] != result.model_version
        ):
            raise ValueError("unknown-user lookup did not return same-version fallback")
        write_json(
            args.output,
            {
                "status": "PASS",
                "scope": "local_memory_store_rehearsal",
                "consumer_acceptance": "pending",
                "active_release_changed": False,
                "input_manifest": reference,
                "consumer_configs": references,
                "consumer_code": [
                    file_reference(str(Path(__file__).with_name(name)))
                    for name in ("load_ml_export.py", "store.py", "schema.py")
                ],
                "model_version": result.model_version,
                "k_requested": manifest["k_requested"],
                "k_effective": manifest["k_effective"],
                "served_users": result.served_users,
                "known_user_readbacks": len(users),
                "unknown_user_fallback": True,
                "final_test_data_read": False,
            },
        )
        print("PASS: bounded M2 export -> MemoryStore -> known/unknown read-back")
        return 0
    except (KeyError, TypeError, ValueError, OSError) as exc:
        print(f"FAIL: {exc}")
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
