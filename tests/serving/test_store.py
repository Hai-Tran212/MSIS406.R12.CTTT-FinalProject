import json
from pathlib import Path

import pytest
import yaml

from serving.schema import collection_name, validate_recommendations
from serving.store import (
    MemoryStore,
    activate_version,
    read_recommendations,
    rollback,
    write_version,
)


ROOT = Path(__file__).parents[2]
CONFIG = yaml.safe_load((ROOT / "configs/serving.yaml").read_text(encoding="utf-8"))
ROWS = json.loads((ROOT / "tests/fixtures/recommendations.json").read_text())
POPULARITY = json.loads((ROOT / "tests/fixtures/popularity.json").read_text())


def load(store, version="model_a", rows=ROWS):
    return write_version(store, rows, version, POPULARITY, len(rows), CONFIG)


def test_known_unknown_activation_and_rollback():
    store = MemoryStore()
    load(store)
    first = activate_version(store, "model_a", "eval_a", CONFIG)

    known = read_recommendations(store, "1", CONFIG)
    unknown = read_recommendations(store, "999", CONFIG)
    assert known["source"] == "personalized"
    assert unknown["source"] == "popularity_fallback"
    assert first["active"]["model_version"] == "model_a"

    rows = [dict(row, model_version="model_b") for row in ROWS]
    load(store, "model_b", rows)
    activate_version(store, "model_b", "eval_b", CONFIG)
    rollback(store, first["active"], CONFIG)
    assert read_recommendations(store, "1", CONFIG)["model_version"] == "model_a"


def test_deterministic_twenty_user_readback():
    rows = [dict(ROWS[0], user_id=str(index)) for index in range(1, 21)]
    store = MemoryStore()
    load(store, rows=rows)
    activate_version(store, "model_a", "eval_a", CONFIG)

    results = [
        read_recommendations(store, str(index), CONFIG) for index in range(1, 21)
    ]

    assert len(results) == 20
    assert all(result["source"] == "personalized" for result in results)


def test_partial_load_does_not_change_active_pointer():
    store = MemoryStore()
    load(store)
    active = activate_version(store, "model_a", "eval_a", CONFIG)["active"]
    store.fail_after = 1
    rows = [dict(row, model_version="model_b") for row in ROWS]

    with pytest.raises(RuntimeError, match="emulator write failure"):
        load(store, "model_b", rows)
    assert store.get_pointer(CONFIG["pointer_path"]) == active


def test_limits_duplicates_and_missing_pointer():
    store = MemoryStore()
    with pytest.raises(ValueError, match="exceeds"):
        write_version(store, ROWS, "too_many", POPULARITY, 21, CONFIG)
    with pytest.raises(RuntimeError, match="no active"):
        read_recommendations(store, "1", CONFIG)

    duplicate = ROWS + [ROWS[0]]
    with pytest.raises(ValueError, match="duplicate"):
        write_version(store, duplicate, "model_a", POPULARITY, 3, CONFIG)


def test_missing_fallback_and_invalid_pointer():
    store = MemoryStore()
    load(store)
    activate_version(store, "model_a", "eval_a", CONFIG)
    collection = collection_name(CONFIG, "model_a")
    del store.collections[collection][CONFIG["popularity_document_id"]]
    with pytest.raises(RuntimeError, match="popularity"):
        read_recommendations(store, "999", CONFIG)

    store.set_pointer(
        CONFIG["pointer_path"], {"model_version": "bad", "collection_name": "bad"}
    )
    with pytest.raises(ValueError, match="invalid"):
        read_recommendations(store, "1", CONFIG)


def test_recommendation_validation_is_strict():
    with pytest.raises(ValueError, match="distinct"):
        validate_recommendations(
            [
                {"product_id": "1", "rank": 1, "score": 0.1},
                {"product_id": "1", "rank": 2, "score": 0.2},
            ],
            2,
        )
    with pytest.raises(ValueError, match="contiguous"):
        validate_recommendations([{"product_id": "1", "rank": 2, "score": 0.1}], 1)


def test_retention_and_indexing_contract_is_explicit():
    assert CONFIG["namespace"] == "dev"
    assert CONFIG["retention_validated_versions"] >= 1
    assert CONFIG["indexing"]["recommendations"] == "exempt"
