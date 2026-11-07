"""Check the M02 agreement with tiny synthetic examples, without training a model.

Intuition: a hand-checkable example makes leakage and denominator mistakes visible.
Details: this bounded Python oracle checks full Silver rows, computes expected
temporal artifacts, and compares them with an independently authored JSON file.
It is not the distributed preparation stage and never opens a real final test.
"""

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import sys

import yaml

from common.data_contract import load_contract
from models.protocol import load_protocol, utc_timestamp


def read_fixture(path, contract):
    """Require real Silver-shaped events; case names are fixture metadata only."""
    if path.stat().st_size > 128 * 1024:
        raise ValueError("ML fixture is limited to 128 KiB")
    fixture = json.loads(path.read_text(encoding="utf-8"))
    if fixture["fixture_version"] != 1:
        raise ValueError("unsupported ML fixture version")
    if fixture["scope"] != "synthetic_only":
        raise ValueError("this oracle accepts synthetic fixtures only")
    records = fixture["records"]
    if not 1 <= len(records) <= 200:
        raise ValueError("ML fixture requires 1..200 synthetic records")
    if fixture["silver_contract_version"] != contract["contract_version"]:
        raise ValueError("fixture Silver contract version mismatch")
    fields = {field["name"] for field in contract["silver"]["fields"]}
    names, fingerprints = set(), set()
    for record in records:
        name, event = record["case"], record["event"]
        if not isinstance(name, str) or not name or name in names:
            raise ValueError("fixture case names must be unique nonempty strings")
        names.add(name)
        if set(event) != fields:
            raise ValueError(f"{name}: Silver schema mismatch")
        for field in ("user_id", "product_id", "category_id"):
            if type(event[field]) is not int or not 1 <= event[field] < 2**63:
                raise ValueError(f"{name}: {field} must be a positive BIGINT")
        timestamp = utc_timestamp(event["event_time"])
        if timestamp.strftime("%Y-%m") not in contract["study_months"]:
            raise ValueError(f"{name}: event outside the Silver study months")
        if event["event_date"] != timestamp.date().isoformat():
            raise ValueError(f"{name}: event_date must match UTC event_time")
        if event["event_type"] not in contract["validation"]["valid_event_types"]:
            raise ValueError(f"{name}: unsupported event_type")
        price = event["price"]
        if type(price) not in (int, float) or not math.isfinite(price) or price < 0:
            raise ValueError(f"{name}: invalid Silver price")
        for field in ("category_code", "brand"):
            if not isinstance(event[field], str) or not event[field].strip():
                raise ValueError(f"{name}: {field} must be a normalized string")
        source = event["source_user_session"]
        if source is not None and not isinstance(source, str):
            raise ValueError(f"{name}: source session must be string or null")
        if type(event["source_user_session_valid"]) is not bool:
            raise ValueError(f"{name}: source session validity must be boolean")
        if not isinstance(event["user_session"], str) or not re.fullmatch(
            rf"{event['user_id']}-[0-9]{{8,}}", event["user_session"]
        ):
            raise ValueError(f"{name}: invalid derived session")
        fingerprint = event["event_fingerprint"]
        if not isinstance(fingerprint, str) or not re.fullmatch(
            r"[0-9a-f]{64}", fingerprint
        ):
            raise ValueError(f"{name}: invalid event fingerprint")
        if fingerprint in fingerprints:
            raise ValueError("Silver fingerprints must be unique")
        fingerprints.add(fingerprint)
    return fixture


def window_records(records, window):
    """A half-open interval puts an event at a cutoff in exactly one split."""
    start, end = (utc_timestamp(window[key]) for key in ("start", "end"))
    return [
        row
        for row in records
        if start <= utc_timestamp(row["event"]["event_time"]) < end
    ]


def prepare_example(records, train_window, holdout_window, protocol):
    """Learn eligibility from positive train interactions, then inspect future labels.

    First filter time, then weights, then aggregate. Only after checking aggregate
    validity may we build deterministic maps. Holdout events cannot create IDs.
    """
    train = window_records(records, train_window)
    holdout = window_records(records, holdout_window)
    preferences = defaultdict(float)
    weighted_count = 0
    for row in train:
        event = row["event"]
        weight = protocol["event_weights"][event["event_type"]]
        if weight <= 0:
            continue
        weighted_count += 1
        preferences[event["user_id"], event["product_id"]] += weight
    if not preferences or any(
        not math.isfinite(p) or p <= 0 for p in preferences.values()
    ):
        raise ValueError("aggregated preferences must be nonempty, finite and positive")
    users = sorted({user for user, _ in preferences})
    items = sorted({item for _, item in preferences})
    user_map = {user: index for index, user in enumerate(users)}
    item_map = {item: index for index, item in enumerate(items)}
    purchases = [
        row["event"]
        for row in holdout
        if row["event"]["event_type"] == protocol["target_event"]
    ]
    pairs = {(row["user_id"], row["product_id"]) for row in purchases}
    cold_users = {(user, item) for user, item in pairs if user not in user_map}
    cold_items = {(user, item) for user, item in pairs if item not in item_map}
    eligible = pairs - cold_users - cold_items
    labels = defaultdict(set)
    for user, item in eligible:
        labels[user_map[user]].add(item_map[item])
    return {
        "splits": {
            "train": sorted(row["case"] for row in train),
            "holdout": sorted(row["case"] for row in holdout),
        },
        "counts": {
            "train_events": len(train),
            "weighted_train_events": weighted_count,
            "train_users": len(users),
            "train_items": len(items),
            "train_interactions": len(preferences),
            "purchase_events": len(purchases),
            "distinct_purchase_pairs": len(pairs),
            "raw_label_users": len({user for user, _ in pairs}),
            "raw_label_items": len({item for _, item in pairs}),
            "cold_users": len({user for user, _ in cold_users}),
            "cold_items": len({item for _, item in cold_items}),
            "cold_user_pairs": len(cold_users),
            "cold_item_pairs": len(cold_items),
            "both_cold_pairs": len(cold_users & cold_items),
            "eligible_pairs": len(eligible),
            "evaluation_users": len(labels),
            "excluded_label_users": len({user for user, _ in pairs}) - len(labels),
        },
        "user_map": [
            {"user_id": raw, "user_idx": index} for raw, index in user_map.items()
        ],
        "item_map": [
            {"product_id": raw, "item_idx": index} for raw, index in item_map.items()
        ],
        "train_interactions": [
            {
                "user_idx": user_map[user],
                "item_idx": item_map[item],
                "preference": value,
            }
            for (user, item), value in sorted(preferences.items())
        ],
        "candidate_item_indices": list(range(len(items))),
        "k_effective": min(protocol["k"], len(items)),
        "labels": [
            {"user_idx": user, "relevant": sorted(items)}
            for user, items in sorted(labels.items())
        ],
        "evaluation_users": sorted(labels),
    }


def evaluate_example(prepared, predictions, k):
    """Score the frozen population, including users whose predictions are missing.

    Intuition: a failed recommendation is a zero contribution, not permission to
    remove that user. Extra generated users are outside this experiment.
    Details: AP divides hit precisions by min(K, relevant count); recall divides
    hits by relevant count. Coverage uses the same train catalog for every model.
    """
    by_user = {}
    candidates = set(prepared["candidate_item_indices"])
    known_users = set(row["user_idx"] for row in prepared["user_map"])
    for row in predictions:
        user, items = row["user_idx"], row["predicted"]
        if type(user) is not int or user not in known_users or user in by_user:
            raise ValueError("predictions require unique indexed train users")
        if (
            not isinstance(items, list)
            or any(type(item) is not int or item not in candidates for item in items)
            or len(items) != len(set(items))
            or len(items) > min(k, len(candidates))
        ):
            raise ValueError(
                "predictions require distinct candidate indices within effective K"
            )
        by_user[user] = items
    paired, average_precisions, recalls, recommended = [], [], [], set()
    for label in prepared["labels"]:
        items = by_user.get(label["user_idx"], [])
        relevant = set(label["relevant"])
        hits = 0
        precision_sum = 0.0
        for rank, item in enumerate(items[:k], 1):
            if item in relevant:
                hits += 1
                precision_sum += hits / rank
        average_precisions.append(precision_sum / min(k, len(relevant)))
        recalls.append(hits / len(relevant))
        recommended.update(items[:k])
        paired.append({**label, "predicted": items})
    if not paired:
        raise ValueError("evaluation population must not be empty")
    return {
        "paired_predictions": paired,
        "metrics": {
            "evaluation_users": len(paired),
            "missing_prediction_users": sum(not row["predicted"] for row in paired),
            "map_at_k": sum(average_precisions) / len(paired),
            "recall_at_k": sum(recalls) / len(paired),
            "catalog_coverage_at_k": len(recommended) / len(candidates),
        },
    }


def fixture_result(fixture, protocol):
    """Only synthetic examples may exercise final-window semantics during M02."""
    if fixture["scope"] != "synthetic_only":
        raise ValueError("this oracle accepts synthetic fixtures only")
    windows = protocol["windows"]
    development = prepare_example(
        fixture["records"],
        windows["development_train"],
        windows["development_holdout"],
        protocol,
    )
    final = prepare_example(
        fixture["records"], windows["final_train"], windows["final_test"], protocol
    )
    return {
        "protocol_version": protocol["protocol_version"],
        "development": development,
        "final_synthetic": final,
        "development_evaluation": evaluate_example(
            development, fixture["development_predictions"], protocol["k"]
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=Path("tests/fixtures/silver_ml_fixture.json")
    )
    parser.add_argument(
        "--config", type=Path, default=Path("configs/evaluation_protocol.yaml")
    )
    parser.add_argument(
        "--expected", type=Path, default=Path("tests/fixtures/silver_ml_expected.json")
    )
    args = parser.parse_args(argv)
    try:
        protocol = load_protocol(args.config)
        fixture = read_fixture(args.input, load_contract(protocol["silver_contract"]))
        actual = fixture_result(fixture, protocol)
        expected = json.loads(args.expected.read_text(encoding="utf-8"))
        if actual != expected:
            raise ValueError("ML fixture differs from the declared expected results")
    except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as exc:
        print(f"ML fixture validation failed: {exc}", file=sys.stderr)
        return 1
    print("PASS: synthetic ML splits, interactions, maps, labels and ranking metrics")
    return 0


if __name__ == "__main__":
    sys.exit(main())
