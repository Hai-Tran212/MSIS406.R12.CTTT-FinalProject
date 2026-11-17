"""Load the existing contract and the shared study window."""

from common.config import load_yaml
from ingestion.profile_input import RAW_COLUMNS


def load_contract(path):
    contract = load_yaml(path, ("shared_config",))
    shared = load_yaml(contract["shared_config"])
    if contract["timezone"] != shared["project"]["timezone"]:
        raise ValueError("contract timezone must match shared config")
    if [field["name"] for field in contract["raw"]["fields"]] != RAW_COLUMNS:
        raise ValueError("contract must declare the exact nine raw fields in order")
    contract["study_months"] = shared["dataset"]["months"]
    return contract
