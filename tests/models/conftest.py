"""Share small synthetic Silver inputs across Spark ML integration tests.

Intuition: all model tests should use the same contract-valid events, not subtly
incompatible copies. These fixtures create local test artifacts only; the M1
manifest stand-in is not evidence of real-data acceptance.
"""

from datetime import date, datetime
import json
from pathlib import Path

from pyspark.sql import types as T
import pytest

from common.data_contract import load_contract
from common.spark import create_local_spark
from common.storage import file_reference, output_references
from models.preparation import prepare_development
from models.protocol import load_protocol


CONFIG = Path("configs/evaluation_protocol.yaml")
FIXTURE = Path("tests/fixtures/silver_ml_fixture.json")


@pytest.fixture(scope="module")
def spark():
    session = create_local_spark("m2-development-preparation")
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()


@pytest.fixture(scope="module")
def context():
    protocol = load_protocol(CONFIG)
    contract = load_contract(protocol["silver_contract"])
    return protocol, contract


@pytest.fixture(scope="module")
def events(spark, context):
    _, contract = context
    types = {
        "timestamp": T.TimestampType(),
        "date": T.DateType(),
        "long": T.LongType(),
        "double": T.DoubleType(),
        "string": T.StringType(),
        "boolean": T.BooleanType(),
    }
    schema = T.StructType(
        [
            T.StructField(field["name"], types[field["type"]], field["nullable"])
            for field in contract["silver"]["fields"]
        ]
    )
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    rows = []
    for record in fixture["records"]:
        row = dict(record["event"])
        row["event_time"] = datetime.fromisoformat(
            row["event_time"].replace("Z", "+00:00")
        )
        row["event_date"] = date.fromisoformat(row["event_date"])
        rows.append(row)
    return spark.createDataFrame(rows, schema)


@pytest.fixture(scope="module")
def prepared(events, context):
    with prepare_development(events, *context) as result:
        yield result


@pytest.fixture(scope="module")
def upstream(events, tmp_path_factory):
    root = tmp_path_factory.mktemp("synthetic-silver")
    output = root / "producer"
    events.write.partitionBy("event_date").parquet((output / "silver").as_posix())
    manifest = {
        "status": "completed",
        "stage": "bronze_to_silver",
        "run_id": "synthetic",
        "attempt_id": "01",
        "code_sha": "a" * 40,
        "contract_version": "1.0.0",
        "duration_seconds": 0.0,
        "input_manifests": [],
        "input_sources": [file_reference(FIXTURE.as_posix())],
        "config": file_reference("configs/data_contract.yaml"),
        "python_package": None,
        "output_uri": output.as_posix(),
        "output_checksums": output_references(output.as_posix()),
        "counts": {
            "etl_input_events": 27,
            "silver_events": 27,
            "duplicates_removed": 0,
            "quarantine_events": 0,
        },
    }
    path = root / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return output / "silver", path
