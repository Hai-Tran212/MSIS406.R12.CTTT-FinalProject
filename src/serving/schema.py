from __future__ import annotations

import math
import re


def collection_name(config: dict, model_version: str) -> str:
    if not re.fullmatch(config["model_version_pattern"], model_version):
        raise ValueError("unsafe model_version")
    return f"{config['collection_prefix']}{model_version}"


def validate_recommendations(items: list[dict], k_effective: int) -> None:
    if len(items) != k_effective or k_effective < 0:
        raise ValueError("recommendation count differs from k_effective")
    products = [str(item["product_id"]) for item in items]
    ranks = [int(item["rank"]) for item in items]
    if len(products) != len(set(products)):
        raise ValueError("recommendation products must be distinct")
    if ranks != list(range(1, k_effective + 1)):
        raise ValueError("recommendation ranks must be contiguous")
    if any(not math.isfinite(float(item["score"])) for item in items):
        raise ValueError("recommendation scores must be finite")


def validate_row(row: dict, model_version: str, config: dict) -> str:
    if str(row["model_version"]) != model_version:
        raise ValueError("row model_version differs from requested version")
    if int(row["k_requested"]) != int(config["k_requested"]):
        raise ValueError("row k_requested differs from serving config")
    k_effective = int(row["k_effective"])
    if k_effective > int(config["k_requested"]):
        raise ValueError("k_effective exceeds k_requested")
    validate_recommendations(row["recommendations"], k_effective)
    return str(row["user_id"])


def validate_popularity(items: list[dict], config: dict) -> None:
    validate_recommendations(items, len(items))
    if len(items) > int(config["k_requested"]):
        raise ValueError("popularity list exceeds k_requested")
