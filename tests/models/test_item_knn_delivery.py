"""Negative controls for source/data delivery and rerun identity comparisons."""

from copy import deepcopy
import hashlib

import pytest

from compare_item_knn_runs import compare_headers
from verify_item_knn_delivery import verify


def test_delivery_checks_all_categories_and_detects_tampering(tmp_path):
    raw = b"frozen input\n"
    path = tmp_path / "input.bin"
    path.write_bytes(raw)
    ref = {
        "uri": "input.bin",
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    manifest = {"source_files": [], "input_files": [ref], "payload_files": []}
    assert verify(tmp_path, manifest)["verified_files"]["input_files"] == 1
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        verify(tmp_path, manifest)


@pytest.mark.parametrize("uri", ["../outside", "/absolute", "C:/outside", "a\\b"])
def test_delivery_rejects_unsafe_paths(tmp_path, uri):
    with pytest.raises(ValueError, match="relative"):
        verify(
            tmp_path,
            {"source_files": [{"uri": uri}], "input_files": [], "payload_files": []},
        )


@pytest.mark.parametrize("key", ["code_sha", "config", "input_manifests", "counts"])
def test_rerun_header_negative_controls(key):
    expected = {
        k: "fixed"
        for k in (
            "code_sha",
            "config",
            "protocol",
            "popularity_config",
            "input_manifests",
            "input_uri",
            "method_version",
            "protocol_version",
            "generation_scope",
            "counts",
        )
    }
    compare_headers(expected, expected)
    actual = deepcopy(expected)
    actual[key] = "changed"
    with pytest.raises(ValueError, match=key):
        compare_headers(expected, actual)
