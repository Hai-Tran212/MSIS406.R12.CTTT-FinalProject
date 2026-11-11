"""Read one config graph from a checkout, distributed files, or a GCS bundle.

Intuition: moving a YAML file must not silently select a different experiment.
References in a remote bundle stay in that bundle; local configs retain their
existing repo-relative meaning, with a basename fallback for Spark --files.
"""

from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

import yaml

from common.storage import open_text


def resolve_config(reference, owner):
    """Resolve an explicit URI or a same-directory config dependency."""
    reference, owner = str(reference), str(owner)
    if "://" in reference:
        if not reference.startswith("gs://"):
            raise ValueError("configs support only local paths or gs:// URIs")
        if not owner.startswith("gs://"):
            raise ValueError(
                "local config cannot follow remote dependencies; use a GCS bundle"
            )
        return reference
    if owner.startswith("gs://"):
        relative = PurePosixPath(reference)
        parent = PurePosixPath(urlsplit(owner).path).parent
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or relative.parent not in (PurePosixPath("."), PurePosixPath(parent.name))
        ):
            raise ValueError("remote config references must stay in their bundle")
        return owner.rsplit("/", 1)[0] + "/" + relative.name
    path = Path(reference)
    if path.is_file() or path.is_absolute():
        return path.as_posix()
    candidate = Path(owner).parent / path.name
    return candidate.as_posix() if candidate.is_file() else path.as_posix()


def load_yaml(path, references=()):
    """Load bytes through the existing storage layer and resolve declared links."""
    if "://" in str(path):
        parsed = urlsplit(str(path))
        if (
            parsed.scheme != "gs"
            or not parsed.netloc
            or parsed.query
            or parsed.fragment
            or any(
                char in str(path) for char in ("\\", "%", "@", "*", "[", "]", "{", "}")
            )
            or any(part in {".", ".."} for part in parsed.path.split("/"))
            or "//" in parsed.path
        ):
            raise ValueError("invalid config URI")
    with open_text(str(path)) as source:
        settings = yaml.safe_load(source)
    if not isinstance(settings, dict):
        raise ValueError("config must be a YAML mapping")
    for name in references:
        # Each owner validates its schema; preserve absent/invalid fields for it.
        if isinstance(settings.get(name), str):
            settings[name] = resolve_config(settings[name], path)
    return settings
