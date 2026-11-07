"""Keep one explicit agreement about what training and evaluation may observe.

Intuition: time boundaries and eligibility are part of the experiment, not knobs
to adjust after seeing a test score. Load and validate them before reading data.
Details: this module checks the baseline-only contract and its final-window seal;
it does not grant access to real final-test data or execute a model.
"""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path

import yaml

from common.data_contract import load_contract


def utc_timestamp(value):
    """Require explicit UTC so a machine's local timezone cannot move a split."""
    if not isinstance(value, str):
        raise ValueError("timestamp must be a UTC string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() != timedelta(0):
        raise ValueError("timestamp must include UTC timezone")
    return parsed.astimezone(timezone.utc)


def final_window_checksum(protocol):
    """Seal boundary metadata; this is distinct from a real dataset checksum."""
    window = protocol["windows"]["final_test"]
    payload = {"timezone": protocol["timezone"], **window}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def validate_protocol(protocol, contract):
    """Reject unsupported policies instead of silently applying different semantics."""
    policies = {
        "strategy": "baseline_only",
        "objective": "future_purchase_for_known_users",
        "target_event": "purchase",
        "window_convention": "start_inclusive_end_exclusive",
        "candidates": "positive_train_interaction_items",
        "known_users": "positive_train_interaction_users",
        "seen_items": "allow_repeat_purchases",
        "labels": "distinct_candidate_purchase_items",
        "evaluation_users": "known_users_with_at_least_one_eligible_label",
        "missing_predictions": "empty_list_zero_contribution",
        "cold_entities": "report_before_label_eligibility_joins",
        "mapping": "sorted_train_raw_ids_to_int32",
        "ranking_ties": "score_desc_product_id_asc",
        "k_effective": "min_k_candidate_count",
        "catalog_coverage_denominator": "train_candidate_items",
    }
    for name, supported in policies.items():
        if protocol.get(name) != supported:
            raise ValueError(f"unsupported {name}: expected {supported}")
    if (
        not isinstance(protocol.get("protocol_version"), str)
        or not protocol["protocol_version"].strip()
    ):
        raise ValueError("protocol_version is required")
    if protocol["timezone"] != "UTC" or contract["timezone"] != "UTC":
        raise ValueError("ML and Silver must both use UTC")
    if protocol["silver_contract_version"] != contract["contract_version"]:
        raise ValueError("Silver contract version mismatch")
    if type(protocol["k"]) is not int or protocol["k"] < 1:
        raise ValueError("k must be a positive integer")
    weights = protocol["event_weights"]
    if set(weights) != set(contract["validation"]["valid_event_types"]):
        raise ValueError("weights must explicitly cover the Silver event types")
    if (
        any(
            type(weight) not in (int, float) or not math.isfinite(weight) or weight < 0
            for weight in weights.values()
        )
        or weights["purchase"] <= 0
    ):
        raise ValueError(
            "weights must be finite and nonnegative; purchase must be positive"
        )
    if weights["remove_from_cart"] != 0:
        raise ValueError("remove_from_cart must not create positive interactions")
    if protocol["metrics"] != ["map_at_k", "recall_at_k", "catalog_coverage_at_k"]:
        raise ValueError("unsupported ranking metrics")

    windows = protocol["windows"]
    names = ("development_train", "development_holdout", "final_train", "final_test")
    if set(windows) != set(names):
        raise ValueError(
            "baseline-only requires separate development and final windows"
        )
    bounds = {
        name: tuple(utc_timestamp(windows[name][key]) for key in ("start", "end"))
        for name in names
    }
    if any(set(window) != {"start", "end"} for window in windows.values()):
        raise ValueError("window fields must be start and end")
    if any(start >= end for start, end in bounds.values()):
        raise ValueError("every window must have start < end")
    dev_train, dev_holdout, final_train, final_test = (bounds[name] for name in names)
    months = sorted(contract["study_months"])
    study_start = utc_timestamp(months[0] + "-01T00:00:00Z")
    last_month = utc_timestamp(months[-1] + "-01T00:00:00Z")
    study_end = (last_month + timedelta(days=32)).replace(day=1)
    if not (
        dev_train[0] == final_train[0] == study_start
        and dev_train[1] == dev_holdout[0]
        and dev_holdout[1] == final_train[1] == final_test[0]
        and final_test[1] == study_end
    ):
        raise ValueError(
            "windows must form chronological development/refit/test periods"
        )
    policy = protocol["final_test_policy"]
    if (
        policy["development_access"] is not False
        or policy["use_for_model_selection"] is not False
    ):
        raise ValueError("real final-test access and model selection are disabled")
    if (
        policy["required_freeze"]
        != [
            "code_sha",
            "protocol_sha256",
            "input_manifest_sha256",
            "mappings_sha256",
            "model_parameters",
        ]
        or policy["exact_rerun"] != "logged_same_code_config_data"
    ):
        raise ValueError(
            "final-test freeze and exact-rerun requirements must be retained"
        )
    if policy["data_sha256"] is not None and (
        not isinstance(policy["data_sha256"], str)
        or len(policy["data_sha256"]) != 64
        or any(char not in "0123456789abcdef" for char in policy["data_sha256"])
    ):
        raise ValueError("final-test data checksum must be null or a full SHA-256")
    if policy["window_sha256"] != final_window_checksum(protocol):
        raise ValueError("final-test window checksum mismatch")


def load_protocol(path):
    """Load repo-relative context before validating the ML agreement."""
    protocol = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    contract = load_contract(protocol["silver_contract"])
    if protocol["shared_config"] != contract["shared_config"]:
        raise ValueError("ML and Silver must reference the same shared config")
    validate_protocol(protocol, contract)
    return protocol
