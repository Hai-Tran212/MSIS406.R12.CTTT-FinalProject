"""Small local/GCS file helpers for Phase 2; credentials use ADC only."""

from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import re

from google.cloud import storage


def gcs_blob(uri):
    return storage.Blob.from_string(uri, client=storage.Client())


@contextmanager
def open_binary(uri):
    if str(uri).startswith("gs://"):
        blob = gcs_blob(str(uri))
        blob.reload()  # Pin generation throughout a streaming read.
        with blob.open("rb") as source:
            yield source
    else:
        with Path(uri).open("rb") as source:
            yield source


@contextmanager
def open_text(uri):
    with open_binary(uri) as binary:
        with io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as source:
            yield source


def file_reference(uri):
    digest = hashlib.sha256()
    size = 0
    with open_binary(uri) as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return {"uri": str(uri), "sha256": digest.hexdigest(), "bytes": size}


def read_json(uri):
    with open_text(uri) as source:
        return json.load(source)


def write_json(uri, value):
    """Create only; a failed/previous attempt is never overwritten."""
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if str(uri).startswith("gs://"):
        gcs_blob(uri).upload_from_string(
            payload, content_type="application/json", if_generation_match=0
        )
    else:
        path = Path(uri)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as target:
            target.write(payload)


def attempt_path(root, run_id, stage, attempt_id):
    for value in (run_id, stage, attempt_id):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value):
            raise ValueError("invalid run/stage/attempt ID")
    return (
        f"{str(root).rstrip('/')}/run_id={run_id}/stage={stage}"
        f"/attempt_id={attempt_id}"
    )


def reserve_attempt(uri):
    if uri.startswith("gs://"):
        blob = gcs_blob(uri + "/_ATTEMPT.json")
        prefix = blob.name.rsplit("/", 1)[0] + "/"
        if next(blob.bucket.list_blobs(prefix=prefix, max_results=1), None):
            raise FileExistsError(f"attempt already exists: {uri}")
        write_json(uri + "/_ATTEMPT.json", {"status": "started"})
    else:
        Path(uri).mkdir(parents=True, exist_ok=False)


def output_references(root):
    if root.startswith("gs://"):
        blob = gcs_blob(root + "/")
        paths = [
            f"gs://{blob.bucket.name}/{item.name}"
            for item in blob.bucket.list_blobs(prefix=blob.name)
            if item.name.endswith(".parquet")
        ]
    else:
        paths = [path.as_posix() for path in Path(root).rglob("*.parquet")]
    return [file_reference(path) for path in sorted(paths)]
