"""Load the existing contract and the shared study window."""

from pathlib import Path

import yaml

from ingestion.profile_input import RAW_COLUMNS


def load_contract(path):
    path = Path(path)
    contract = yaml.safe_load(path.read_text(encoding="utf-8"))
    shared_path = Path(contract["shared_config"])
    if not shared_path.is_file():
        # --files distributes configs by basename on a Dataproc driver.
        shared_path = Path(shared_path.name)
    shared = yaml.safe_load(shared_path.read_text(encoding="utf-8"))
    if contract["timezone"] != shared["project"]["timezone"]:
        raise ValueError("contract timezone must match shared config")
    if [field["name"] for field in contract["raw"]["fields"]] != RAW_COLUMNS:
        raise ValueError("contract must declare the exact nine raw fields in order")
    contract["study_months"] = shared["dataset"]["months"]
    contract["shared_config"] = shared_path.as_posix()
    return contract
