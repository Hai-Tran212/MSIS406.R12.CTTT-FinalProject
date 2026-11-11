from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from serving.schema import collection_name, validate_popularity, validate_row


@dataclass(frozen=True)
class LoadResult:
    collection: str
    model_version: str
    served_users: int
    fallback_written: bool


class MemoryStore:
    """Small Firestore-shaped emulator used by local tests and development."""

    def __init__(self):
        self.collections: dict[str, dict[str, dict]] = {}
        self.pointers: dict[str, dict] = {}
        self.completed: dict[str, dict] = {}
        self.fail_after: int | None = None

    def set_document(self, collection: str, document_id: str, value: dict) -> None:
        written = sum(len(items) for items in self.collections.values())
        if self.fail_after is not None and written >= self.fail_after:
            raise RuntimeError("emulator write failure")
        self.collections.setdefault(collection, {})[document_id] = dict(value)

    def get_document(self, collection: str, document_id: str) -> dict | None:
        return self.collections.get(collection, {}).get(document_id)

    def set_pointer(self, path: str, value: dict) -> None:
        self.pointers[path] = dict(value)

    def get_pointer(self, path: str) -> dict | None:
        return self.pointers.get(path)


def write_version(
    store: MemoryStore,
    rows: Iterable[dict],
    model_version: str,
    popularity: list[dict],
    declared_served_users: int,
    config: dict,
) -> LoadResult:
    limit = int(config["max_served_users"])
    if declared_served_users > limit:
        raise ValueError("served-user scope exceeds configured limit")
    collection = collection_name(config, model_version)
    if collection in store.collections:
        raise ValueError("model version already exists")
    validate_popularity(popularity, config)

    seen: set[str] = set()
    count = 0
    for row in rows:
        user_id = validate_row(row, model_version, config)
        if user_id in seen:
            raise ValueError("duplicate user_id")
        seen.add(user_id)
        store.set_document(collection, user_id, dict(row))
        count += 1
    if count != declared_served_users:
        raise ValueError("served-user manifest count differs from input")
    store.set_document(
        collection,
        config["popularity_document_id"],
        {"model_version": model_version, "recommendations": popularity},
    )
    store.completed[collection] = {
        "model_version": model_version,
        "served_users": count,
        "fallback": config["popularity_document_id"],
    }
    return LoadResult(collection, model_version, count, True)


def activate_version(
    store: MemoryStore,
    model_version: str,
    evaluation_manifest_id: str,
    config: dict,
) -> dict:
    collection = collection_name(config, model_version)
    if collection not in store.completed:
        raise ValueError("version is not complete")
    previous = store.get_pointer(config["pointer_path"])
    pointer = {
        "model_version": model_version,
        "collection_name": collection,
        "evaluation_manifest_id": evaluation_manifest_id,
    }
    store.set_pointer(config["pointer_path"], pointer)
    return {"previous": previous, "active": pointer}


def read_recommendations(store: MemoryStore, raw_user_id: str, config: dict) -> dict:
    pointer = store.get_pointer(config["pointer_path"])
    if pointer is None:
        raise RuntimeError("no active recommendation version")
    expected = collection_name(config, pointer["model_version"])
    if pointer.get("collection_name") != expected:
        raise ValueError("active pointer collection is invalid")
    result = store.get_document(expected, str(raw_user_id))
    if result is not None:
        return {**result, "source": "personalized"}
    fallback = store.get_document(expected, config["popularity_document_id"])
    if fallback is None:
        raise RuntimeError("active version has no popularity fallback")
    return {**fallback, "source": "popularity_fallback"}


def rollback(store: MemoryStore, pointer: dict, config: dict) -> dict:
    collection = collection_name(config, pointer["model_version"])
    if store.get_pointer(config["pointer_path"]) is None:
        raise RuntimeError("no active version to roll back")
    if collection not in store.completed:
        raise ValueError("rollback version is not complete")
    store.set_pointer(config["pointer_path"], dict(pointer))
    return pointer
