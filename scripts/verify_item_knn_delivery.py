"""Verify Git source plus H03, History and ItemKNN overlay bytes, without Spark."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath


def verify(root, manifest):
    root = Path(root).resolve()
    counts = {}
    seen = set()
    for category in ("source_files", "input_files", "payload_files"):
        references = manifest[category]
        for ref in references:
            rel = PurePosixPath(ref["uri"])
            if (
                rel.is_absolute()
                or ".." in rel.parts
                or "\\" in str(rel)
                or ":" in str(rel)
            ):
                raise ValueError("delivery paths must be relative and inside receiver")
            if str(rel) in seen:
                raise ValueError("duplicate delivery path")
            seen.add(str(rel))
            path = (root / str(rel)).resolve()
            if not path.is_relative_to(root):
                raise ValueError("delivery path escaped receiver")
            raw = path.read_bytes()
            if (
                len(raw) != ref["bytes"]
                or hashlib.sha256(raw).hexdigest() != ref["sha256"]
            ):
                raise ValueError(f"delivery checksum/size mismatch: {rel}")
        counts[category] = len(references)
    return {"status": "passed", "verified_files": counts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--manifest", required=True)
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    print(json.dumps(verify(args.root, manifest)))


if __name__ == "__main__":
    main()
