"""Share only the artifact boundary used by both development baselines.

Intuition: models should consume the same frozen preparation receipt, and a
successful write must preserve values, not merely row counts.
Schema: a completed ml_preparation manifest plus named Parquet DataFrames.
Pipeline: verify upstream bytes/protocol -> compute in the caller -> compare
written tables against those computed frames before the caller publishes.
"""

from common.storage import read_json
from models.artifacts import artifact_path
from models.prepare_training_data import validate_preparation_manifest


def preparation_input(path, root, protocol_ref):
    """Follow the development receipt; never infer inputs by scanning Silver."""
    source = read_json(artifact_path(path).as_posix())
    validate_preparation_manifest(source)
    if artifact_path(source["output_uri"]) != artifact_path(root):
        raise ValueError("input must be the preparation manifest's output directory")
    if source["config"] != protocol_ref:
        raise ValueError("baseline and preparation must use the identical protocol")
    return source


def validate_outputs(spark, root, expected):
    """Compare complete multisets: equal row counts alone cannot prove a good write."""
    outputs = {}
    for name, frame in expected.items():
        uri = (root / name).as_posix()
        actual = spark.read.parquet(uri)
        rows = frame.count()
        schema = dict(frame.dtypes)
        if (
            dict(actual.dtypes) != schema
            or actual.count() != rows
            or frame.exceptAll(actual.select(frame.columns)).limit(1).count()
        ):
            raise ValueError(f"{name}: read-back differs from the computed output")
        outputs[name] = {"uri": uri, "rows": rows, "schema": schema}
    return outputs
