"""Independent small reference, late-neighbor counterexample and artifact gates."""

from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
import inspect
import json
import math
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from pyspark.sql import functions as F

from common.storage import file_reference, read_json
from models.compare_four_methods import descriptive_analysis
from models import item_knn as model, prepare_training_data, run_item_knn as stage


def reference(rows, products, users, k, neighbors=50):
    histories = {}
    popularity = {i: 0 for i in products}
    for u, i, p in rows:
        histories.setdefault(u, set()).add(i)
        popularity[i] += p
    result = {}
    for u in users:
        peers = {v: h for v, h in histories.items() if v != u}
        support = {i: sum(i in h for h in peers.values()) for i in products}
        totals = {}
        for i in histories.get(u, set()):
            edges = []
            for j in products:
                co = sum(i in h and j in h for h in peers.values()) if i != j else 0
                if not co:
                    continue
                s = co / (math.sqrt(support[i] * support[j]) + 10)
                q = int(
                    Decimal(str(s * 1e9)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
                )
                if q > 0:
                    edges.append((j, q))
            for j, q in sorted(edges, key=lambda x: (-x[1], products[x[0]]))[
                :neighbors
            ]:
                totals[j] = totals.get(j, 0) + q
        m = min(k, len(products))
        selected = sorted(totals, key=lambda i: (-totals[i], products[i]))[:m]
        chosen = [
            (i, float(2 * m - r), totals[i], "knn") for r, i in enumerate(selected)
        ]
        for r, i in enumerate(
            sorted(products, key=lambda i: (-popularity[i], products[i]))[:m]
        ):
            if i not in selected:
                chosen.append((i, float(m - r), 0, "popularity"))
        result[u] = chosen[:m]
    return result


@pytest.fixture(scope="module")
def knn_data(spark):
    rows = [
        (0, 0, 2.0),
        (0, 1, 2.0),
        (1, 0, 1.0),
        (1, 2, 1.0),
        (2, 0, 1.0),
        (2, 2, 5.0),
        (2, 3, 2.0),
        (3, 4, 256.0),
    ]
    products = {0: 300, 1: 100, 2: 200, 3: 400, 4: 50}
    users = [0, 1, 2, 3, 4]
    return (
        rows,
        products,
        users,
        spark.createDataFrame(rows, "user_idx int, item_idx int, preference double"),
        spark.createDataFrame(
            [(p, i) for i, p in products.items()], "product_id long, item_idx int"
        ),
        spark.createDataFrame([(u,) for u in users], "user_idx int"),
    )


def collect(frames):
    return {
        u: [(r.item_idx, r.score, r.raw_score_q, r.origin) for r in rows]
        for u, rows in _group(
            frames["recommendation_diagnostics"].orderBy("user_idx", "rank").collect()
        ).items()
    }


def _group(rows):
    groups = {}
    for r in rows:
        groups.setdefault(r.user_idx, []).append(r)
    return groups


def test_exact_reference_repartition_and_small_catalog(knn_data):
    rows, products, users, train, catalog, requested = knn_data
    config = model.load_item_knn_config("configs/item_knn.yaml")
    with model.fit_item_knn(train, catalog, requested, 10, config) as (
        frames,
        workload,
    ):
        actual = collect(frames)
        assert actual == reference(rows, products, users, 10)
        assert all(len(v) == len(products) for v in actual.values())
        assert all(len({x[0] for x in v}) == len(products) for v in actual.values())
        assert all(x[3] == "popularity" for x in actual[3] + actual[4])
        assert workload["cooccurrence_rows"] == 10
        original = frames["predictions"].orderBy("user_idx").collect()
    with model.fit_item_knn(
        train.repartition(3),
        catalog.repartition(2),
        requested.repartition(2),
        10,
        config,
    ) as (frames, _):
        assert collect(frames) == actual
        assert frames["predictions"].orderBy("user_idx").collect() == original


def test_late_top_one_keeps_peer_edge(spark):
    # Global tie A-B/A-C would select B by raw ID; B has no remaining peer.
    train = spark.createDataFrame(
        [(0, 0, 1.0), (0, 1, 1.0), (1, 0, 1.0), (1, 2, 1.0)],
        "user_idx int, item_idx int, preference double",
    )
    catalog = spark.createDataFrame(
        [(10, 0), (20, 1), (30, 2)], "product_id long, item_idx int"
    )
    users = spark.createDataFrame([(0,)], "user_idx int")
    config = model.load_item_knn_config("configs/item_knn.yaml")
    config["neighbours"] = 1  # Algorithm counterexample, not a producer configuration.
    with model.fit_item_knn(train, catalog, users, 2, config) as (frames, _):
        edges = frames["neighbors"].collect()
        assert [
            (r.source_item_idx, r.item_idx, r.peer_cooccurrence) for r in edges
        ] == [(0, 2, 1)]
        assert edges[0].similarity_q == 90909091
        assert collect(frames)[0][0] == (2, 4.0, 90909091, "knn")


@pytest.mark.parametrize("damage", ["duplicate", "nan", "negative", "catalog"])
def test_invalid_inputs(knn_data, damage):
    *_, train, catalog, users = knn_data
    if damage == "duplicate":
        train = train.unionByName(train.limit(1))
    elif damage == "nan":
        train = train.withColumn("preference", F.lit(float("nan")))
    elif damage == "negative":
        train = train.withColumn("preference", F.lit(-1.0))
    else:
        catalog = catalog.filter("item_idx != 1")
    with pytest.raises(ValueError):
        with model.fit_item_knn(
            train,
            catalog,
            users,
            3,
            model.load_item_knn_config("configs/item_knn.yaml"),
        ):
            pytest.fail("invalid input accepted")


@pytest.mark.parametrize(
    "change",
    [
        {"shrinkage": 11},
        {"neighbours": 51},
        {"similarity_scope": "global"},
        {"aggregation": "sum_double"},
        {"similarity_quantization_decimals": 8},
        {"limits": {"max_expansion_rows": 2000000}},
    ],
)
def test_config_policy(tmp_path, change):
    config = model.load_item_knn_config("configs/item_knn.yaml")
    config.update(change)
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError, match="unsupported|limits"):
        model.load_item_knn_config(path)


def test_guards_before_materializing_joins(knn_data, monkeypatch):
    *_, train, catalog, users = knn_data
    config = model.load_item_knn_config("configs/item_knn.yaml")
    config["limits"]["max_cooccurrence_rows"] = 1
    with pytest.raises(ValueError, match="cooccurrence rows"):
        model.training_statistics(train, config["limits"])
    config["limits"]["max_cooccurrence_rows"] = 1000000
    support, cooc, _ = model.training_statistics(train, config["limits"])
    scores = (
        train.groupBy("item_idx")
        .agg(F.sum("preference").alias("score"))
        .join(catalog, "item_idx")
    )
    config["limits"]["max_expansion_rows"] = 1
    with pytest.raises(ValueError, match="expansion rows"):
        model.score_statistics(train, catalog, users, support, cooc, scores, 3, config)
    assert "label" not in inspect.signature(model.fit_item_knn).parameters
    assert "development_labels" not in inspect.getsource(model)


def test_artifact_roundtrip_tamper_and_failure(spark, upstream, tmp_path, monkeypatch):
    prep_args = SimpleNamespace(
        input=str(upstream[0]),
        input_manifest=str(upstream[1]),
        output=str(tmp_path / "prepared"),
        config="configs/evaluation_protocol.yaml",
        run_id="knn-fixture",
        attempt_id="01",
        code_sha="a" * 40,
    )
    prep = prepare_training_data.run_stage(spark, prep_args)
    args = SimpleNamespace(
        input=prep["output_uri"],
        input_manifest=prep["output_uri"] + "/manifest.json",
        output=str(tmp_path / "knn"),
        config="configs/item_knn.yaml",
        run_id="knn-fixture",
        attempt_id="01",
        code_sha="b" * 40,
    )
    manifest = stage.run_stage(spark, args)
    assert manifest["counts"]["evaluation_users"] == 2
    assert manifest["final_test_data_read"] is False
    assert stage.read_back(spark, manifest) == read_json(manifest["metrics"]["uri"])
    with pytest.raises(FileExistsError):
        stage.run_stage(spark, args)
    wrong = deepcopy(manifest)
    wrong["implementation_files"][0]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="identity"):
        stage.validate_item_knn_manifest(wrong)
    path = Path(manifest["metrics"]["uri"])
    original = path.read_bytes()
    metrics = read_json(str(path))
    metrics["map_at_k"] = 0.999
    path.write_text(json.dumps(metrics))
    with pytest.raises(ValueError, match="checksum"):
        stage.validate_item_knn_manifest(manifest)
    wrong = deepcopy(manifest)
    wrong["metrics"] = file_reference(str(path))
    with pytest.raises(ValueError, match="recomputed metric"):
        stage.read_back(spark, wrong)
    path.write_bytes(original)
    monkeypatch.setattr(
        stage,
        "read_back",
        lambda *_: (_ for _ in ()).throw(ValueError("injected failure")),
    )
    args.attempt_id = "02"
    with pytest.raises(ValueError, match="injected failure"):
        stage.run_stage(spark, args)
    assert not list(Path(args.output).rglob("attempt_id=02/manifest.json"))


def test_cli_and_metadata_reject_before_payload(tmp_path, monkeypatch):
    monkeypatch.setattr(stage, "create_local_spark", lambda *_: pytest.fail("no Spark"))
    argv = [
        "--input",
        "gs://unapproved/prep",
        "--input-manifest",
        "unused",
        "--output",
        "unused",
        "--config",
        "configs/item_knn.yaml",
        "--run-id",
        "guard",
        "--attempt-id",
        "01",
        "--code-sha",
        "c" * 40,
    ]
    assert stage.main(argv) == 1
    with pytest.raises(SystemExit):
        stage.main(argv + ["--mode", "final_test"])
    metadata = tmp_path / "oversize.json"
    metadata.write_text(
        json.dumps(
            {
                "counts": {
                    "train_users": 2697,
                    "train_interactions": 100001,
                    "evaluation_users": 78,
                    "train_items": 11188,
                }
            }
        )
    )
    monkeypatch.setattr(
        stage, "preparation_input", lambda *_: pytest.fail("guard must run first")
    )
    args = SimpleNamespace(
        input=str(tmp_path / "prep"),
        input_manifest=str(metadata),
        output=str(tmp_path / "out"),
        config="configs/item_knn.yaml",
        run_id="guard",
        attempt_id="01",
        code_sha="c" * 40,
    )
    with pytest.raises(ValueError, match="interactions exceed"):
        stage.run_stage(
            SimpleNamespace(sparkContext=SimpleNamespace(master="local[2]")), args
        )


def test_paired_analysis_has_known_zero_interval_and_seen_attribution():
    predictions = {"a": {0: [1, 2], 1: [1, 2]}, "b": {0: [1, 2], 1: [1, 2]}}
    result = descriptive_analysis(predictions, {0: {1}, 1: {2}}, {0: {1}, 1: set()}, 2)
    assert result["metrics"]["a"]["map_at_k"] == 0.75
    assert result["metrics"]["a"]["recall_at_k"] == 1
    assert result["outcomes"]["a"]["seen_label_hits"] == 1
    assert result["outcomes"]["a"]["unseen_label_hits"] == 1
    assert result["comparisons"][0]["mean_top_k_jaccard"] == 1
    for delta in result["comparisons"][0]["differences"].values():
        assert delta == {"a_minus_b": 0, "percentile_95_ci": [0, 0]}
    with pytest.raises(ValueError, match="population"):
        descriptive_analysis({"bad": {0: [1, 2]}}, {0: {1}, 1: {2}}, {}, 2)
