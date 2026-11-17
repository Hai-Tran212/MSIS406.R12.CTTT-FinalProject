"""Keep ML artifact paths portable without changing ML computation.

Intuition: Spark owns distributed Parquet/model I/O; Python owns small receipts
and checksum inventories. Local artifacts use pathlib. GCS paths expose only
the path operations used by these stages and delegate object I/O to common.storage.
Remote execution is explicit at CLI boundaries; constructing a path performs no I/O.
"""

import fnmatch
import os
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from google.api_core.exceptions import PreconditionFailed

from common import storage


class GCSPath(PurePosixPath):
    """A path to an immutable object/prefix, not a mounted local filesystem."""

    def __str__(self):
        value = super().__str__()
        return value.replace("gs:/", "gs://", 1) if value.startswith("gs:/") else value

    def resolve(self):
        return self

    def is_file(self):
        return storage.gcs_blob(self.as_posix()).exists()

    def exists(self):
        blob = storage.gcs_blob(self.as_posix().rstrip("/") + "/")
        return (
            next(blob.bucket.list_blobs(prefix=blob.name, max_results=1), None)
            is not None
        )

    def mkdir(self, parents=False, exist_ok=False):
        if exist_ok:
            raise ValueError("GCS attempts must be create-only")
        try:
            storage.reserve_attempt(self.as_posix())
        except PreconditionFailed as exc:
            raise FileExistsError(
                "attempt already reserved; use a new attempt_id"
            ) from exc

    def rglob(self, pattern):
        if pattern not in {"*", "*.parquet"}:
            raise ValueError("unsupported ML artifact inventory pattern")
        blob = storage.gcs_blob(self.as_posix().rstrip("/") + "/")
        return (
            artifact_path(f"gs://{blob.bucket.name}/{item.name}")
            for item in blob.bucket.list_blobs(prefix=blob.name)
            if not item.name.endswith("/")
            and fnmatch.fnmatch(PurePosixPath(item.name).name, pattern)
        )


def artifact_path(value):
    """Normalize identities and reject ambiguous/unsupported remote paths."""
    value = str(value)
    if value.startswith("gs://"):
        parsed = urlsplit(value)
        if (
            not parsed.netloc
            or parsed.query
            or parsed.fragment
            or any(char in value for char in ("\\", "%", "@", "*", "[", "]", "{", "}"))
            or any(part in {".", ".."} for part in parsed.path.split("/"))
            or "//" in parsed.path
        ):
            raise ValueError("invalid GCS artifact URI")
        return GCSPath(value.rstrip("/"))
    if "://" in value:
        raise ValueError("ML artifacts support only local paths or gs:// URIs")
    return Path(value).resolve()


def check_execution(args, master=None):
    """Require explicit GCS mode before credentials, Spark, or object access."""
    mode = getattr(args, "storage", "local")
    if mode not in {"local", "gcs"}:
        raise ValueError("unsupported storage mode")
    for name in ("input", "input_manifest", "output", "config", "python_package"):
        value = getattr(args, name, None)
        if name == "config":
            value = getattr(args, "config_uri", None) or value
        if value:
            path = artifact_path(value)
            if isinstance(path, GCSPath) != (mode == "gcs"):
                raise ValueError(
                    "storage mode must match all input/output/config/package paths"
                )
    master = master or os.environ.get("SPARK_MASTER", "local[*]")
    if mode == "local" and not master.startswith("local"):
        raise ValueError("non-local Spark requires explicit --storage gcs")


def check_manifest_access(value, mode):
    """Default validator mode cannot follow cloud references hidden in local JSON."""
    if isinstance(value, dict):
        for item in value.values():
            check_manifest_access(item, mode)
    elif isinstance(value, list):
        for item in value:
            check_manifest_access(item, mode)
    elif isinstance(value, str) and "://" in value:
        artifact_path(value)
        if mode != "gcs":
            raise ValueError("cloud manifest validation requires --storage gcs")
