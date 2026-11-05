"""Upload a local file once: matching SHA-256 skips, collisions fail."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

from google.api_core.exceptions import GoogleAPICallError, PreconditionFailed
from google.auth.exceptions import GoogleAuthError
from google.cloud import storage

from common.storage import attempt_path, write_json
from ingestion.profile_input import sha256_file


def upload_immutable(bucket_name, object_name, local_path, *, client=None):
    path = Path(local_path)
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"input must be a nonempty file: {path}")
    if not bucket_name or not object_name or object_name.startswith("/"):
        raise ValueError("bucket and relative object name are required")
    before = path.stat()
    checksum = sha256_file(path)
    client = client or storage.Client()
    blob = client.bucket(bucket_name).blob(object_name)

    def check_existing():
        blob.reload(client=client)
        if (blob.metadata or {}).get(
            "sha256"
        ) != checksum or blob.size != before.st_size:
            raise FileExistsError(
                f"immutable collision: gs://{bucket_name}/{object_name}"
            )
        return "skipped_same_checksum"

    if blob.exists(client=client):
        status = check_existing()
    else:
        blob.metadata = {"sha256": checksum, "source_file": path.name}
        try:
            blob.upload_from_filename(str(path), if_generation_match=0)
            status = "uploaded"
        except PreconditionFailed:
            status = (
                check_existing()
            )  # A concurrent creator still cannot be overwritten.
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("source changed during upload; do not accept this object")
    return {
        "uri": f"gs://{bucket_name}/{object_name}",
        "sha256": checksum,
        "bytes": before.st_size,
        "generation": str(blob.generation),
        "upload_status": status,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--object", required=True)
    parser.add_argument("--source-month", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    args = parser.parse_args(argv)
    try:
        datetime.strptime(args.source_month, "%Y-%m")
        output = attempt_path(
            args.output, args.run_id, "bronze_upload", args.attempt_id
        )
        reference = upload_immutable(args.bucket, args.object, args.input)
        write_json(
            output + "/manifest.json",
            {
                "status": "completed",
                "stage": "bronze_upload",
                "run_id": args.run_id,
                "attempt_id": args.attempt_id,
                "source_month": args.source_month,
                "source": reference,
            },
        )
    except (OSError, ValueError, GoogleAPICallError, GoogleAuthError) as exc:
        print(f"Bronze upload failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"{reference['upload_status']}: {reference['uri']}; "
        f"manifest={output}/manifest.json"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
