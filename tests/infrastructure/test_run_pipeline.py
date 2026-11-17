"""Runner acceptance tests; optional serving uses marker commands, not Firestore."""

from copy import deepcopy
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest
import yaml

from common.storage import attempt_path, file_reference, read_json, write_json
import run_pipeline as runner


@pytest.fixture
def case(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(["src", "scripts"]))
    source = tmp_path / "input.csv"
    source.write_text("synthetic runner fixture\n", encoding="utf-8")
    manifest = tmp_path / "input_manifest.json"
    write_json(
        manifest.as_posix(),
        {
            "status": "completed",
            "output_checksums": [file_reference(source.as_posix())],
        },
    )
    config = tmp_path / "pipeline.yaml"
    config.write_text(
        Path("configs/pipeline.yaml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    args = SimpleNamespace(
        input=manifest.as_posix(),
        output=(tmp_path / "outputs").as_posix(),
        config=config.as_posix(),
        run_id="test",
        attempt_id="01",
        code_sha="a" * 40,
        python_package=None,
        reuse_summary=None,
    )
    return args


def configure(args, name, key, value):
    settings = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    settings["stages"][name][key] = value
    Path(args.config).write_text(yaml.safe_dump(settings), encoding="utf-8")


def summary_path(args):
    return (
        attempt_path(args.output, args.run_id, "pipeline", args.attempt_id)
        + "/pipeline_summary.json"
    )


def test_success_accepted_manifests_and_immutable_attempt(case):
    result = runner.run_pipeline(case)
    assert result["status"] == "completed"
    assert [item["status"] for item in result["stages"].values()] == ["completed"] * 3
    silver_ref = result["stages"]["bronze_to_silver"]["accepted_manifest"]
    for name in ("analytics", "ml"):
        stage = read_json(result["stages"][name]["accepted_manifest"]["uri"])
        assert stage["input_manifests"] == [silver_ref]
    assert result["cleanup"] == {"status": "not_needed"}
    before = Path(summary_path(case)).read_bytes()
    with pytest.raises(FileExistsError):
        runner.run_pipeline(case)
    assert Path(summary_path(case)).read_bytes() == before


@pytest.mark.parametrize("option", ["--fail", "--invalid-manifest"])
def test_silver_failure_blocks_both_consumers(case, option):
    configure(
        case,
        "bronze_to_silver",
        "command",
        [
            "python",
            "tests/fixtures/pipeline_stage.py",
            "--stage",
            "bronze_to_silver",
            option,
        ],
    )
    result = runner.run_pipeline(case)
    assert result["status"] == "failed"
    assert [stage["status"] for stage in result["stages"].values()] == [
        "failed",
        "blocked",
        "blocked",
    ]
    assert result["stages"]["bronze_to_silver"]["accepted_manifest"] is None


@pytest.mark.parametrize("failed", ["analytics", "ml"])
def test_branch_failure_does_not_suppress_sibling(case, failed):
    configure(
        case,
        failed,
        "command",
        ["python", "tests/fixtures/pipeline_stage.py", "--stage", failed, "--fail"],
    )
    result = runner.run_pipeline(case)
    sibling = "ml" if failed == "analytics" else "analytics"
    assert result["status"] == "failed"
    assert result["stages"][failed]["exit_code"] == 7
    assert result["stages"][sibling]["status"] == "completed"


def test_owner_validator_failure_does_not_suppress_ml(case):
    configure(
        case,
        "analytics",
        "validator",
        ["python", "tests/fixtures/pipeline_stage.py", "--validate", "--fail"],
    )
    result = runner.run_pipeline(case)
    assert result["status"] == "failed"
    assert result["stages"]["analytics"]["exit_code"] == 0
    assert "validator failed" in result["stages"]["analytics"]["error"]
    assert result["stages"]["analytics"]["accepted_manifest"] is None
    assert result["stages"]["ml"]["status"] == "completed"


def test_retry_only_failed_ml_with_new_attempt_preserves_accepted_bytes(case):
    configure(
        case,
        "ml",
        "command",
        ["python", "tests/fixtures/pipeline_stage.py", "--stage", "ml", "--fail"],
    )
    first = runner.run_pipeline(case)
    assert first["status"] == "failed"
    accepted = {
        name: first["stages"][name]["accepted_manifest"]
        for name in ("bronze_to_silver", "analytics")
    }
    original = {name: Path(ref["uri"]).read_bytes() for name, ref in accepted.items()}
    case.reuse_summary = summary_path(case)
    case.attempt_id = "02"
    configure(
        case,
        "ml",
        "command",
        ["python", "tests/fixtures/pipeline_stage.py", "--stage", "ml"],
    )
    second = runner.run_pipeline(case)
    assert second["status"] == "completed"
    assert [stage["status"] for stage in second["stages"].values()] == [
        "reused",
        "reused",
        "completed",
    ]
    for name, ref in accepted.items():
        assert second["stages"][name]["accepted_manifest"] == ref
        assert Path(ref["uri"]).read_bytes() == original[name]
    assert "attempt_id=02" in second["stages"]["ml"]["accepted_manifest"]["uri"]


def add_serving(args, *options):
    settings = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    settings["stages"]["serving"] = {
        **settings["stages"]["ml"],
        "command": [
            "python",
            "tests/fixtures/pipeline_stage.py",
            "--stage",
            "serving",
            *options,
        ],
    }
    Path(args.config).write_text(yaml.safe_dump(settings), encoding="utf-8")


def test_retry_serving_reuses_all_accepted_spark_stages(case):
    add_serving(case, "--fail")
    first = runner.run_pipeline(case)
    assert first["status"] == "failed"
    assert first["stages"]["serving"]["exit_code"] == 7
    accepted = {
        name: first["stages"][name]["accepted_manifest"] for name in runner.STAGES
    }
    original = {name: Path(ref["uri"]).read_bytes() for name, ref in accepted.items()}
    case.reuse_summary = summary_path(case)
    case.attempt_id = "02"
    add_serving(case)
    second = runner.run_pipeline(case)
    assert second["status"] == "completed"
    assert [stage["status"] for stage in second["stages"].values()] == [
        "reused",
        "reused",
        "reused",
        "completed",
    ]
    for name, ref in accepted.items():
        assert second["stages"][name]["accepted_manifest"] == ref
        assert Path(ref["uri"]).read_bytes() == original[name]
        assert not (Path(second["logs"]) / f"{name}.log").exists()
    serving = read_json(second["stages"]["serving"]["accepted_manifest"]["uri"])
    assert serving["input_manifests"] == [accepted["ml"]]
    assert serving["attempt_id"] == "02"


@pytest.mark.parametrize("failed", ["bronze_to_silver", "ml", "analytics"])
def test_serving_depends_on_accepted_ml_not_analytics(case, failed):
    add_serving(case)
    configure(
        case,
        failed,
        "command",
        ["python", "tests/fixtures/pipeline_stage.py", "--stage", failed, "--fail"],
    )
    result = runner.run_pipeline(case)
    assert result["status"] == "failed"
    expected = "completed" if failed == "analytics" else "blocked"
    assert result["stages"]["serving"]["status"] == expected
    if failed == "analytics":
        serving = read_json(result["stages"]["serving"]["accepted_manifest"]["uri"])
        assert serving["input_manifests"] == [
            result["stages"]["ml"]["accepted_manifest"]
        ]


def test_serving_owner_validator_rejects_result(case):
    add_serving(case)
    configure(
        case,
        "serving",
        "validator",
        ["python", "tests/fixtures/pipeline_stage.py", "--validate", "--fail"],
    )
    result = runner.run_pipeline(case)
    assert result["status"] == "failed"
    assert result["stages"]["ml"]["status"] == "completed"
    assert result["stages"]["serving"]["accepted_manifest"] is None
    assert "owner validator failed" in result["stages"]["serving"]["error"]


def test_optional_serving_cannot_silently_use_dataproc(case, monkeypatch):
    add_serving(case)
    settings = yaml.safe_load(Path(case.config).read_text(encoding="utf-8"))
    settings["execution"] = "dataproc"
    Path(case.config).write_text(yaml.safe_dump(settings), encoding="utf-8")
    monkeypatch.setattr(runner, "read_json", lambda _: pytest.fail("unexpected I/O"))
    with pytest.raises(
        ValueError, match="serving integration currently requires local"
    ):
        runner.run_pipeline(case)


@pytest.mark.parametrize(
    "change", ["code", "contract", "config", "input", "output", "package", "validator"]
)
def test_reuse_rejects_changed_provenance_or_artifacts(case, change):
    first = runner.run_pipeline(case)
    case.reuse_summary = summary_path(case)
    case.attempt_id = "02"
    if change == "code":
        case.code_sha = "b" * 40
    elif change == "contract":
        configure(case, "bronze_to_silver", "contract_version", "2.0.0")
    elif change == "config":
        alternate = Path(case.config).with_name("alternate.yaml")
        alternate.write_text("changed: true\n", encoding="utf-8")
        configure(case, "bronze_to_silver", "config", alternate.as_posix())
    elif change == "input":
        source = read_json(case.input)
        source["new_selection"] = True
        Path(case.input).write_text(json.dumps(source), encoding="utf-8")
    elif change == "output":
        silver = read_json(
            first["stages"]["bronze_to_silver"]["accepted_manifest"]["uri"]
        )
        Path(silver["output_checksums"][0]["uri"]).write_text(
            "tampered", encoding="utf-8"
        )
    elif change == "package":
        package = Path(case.config).with_name("project.zip")
        package.write_bytes(b"different package")
        case.python_package = package.as_posix()
    else:
        configure(
            case,
            "bronze_to_silver",
            "validator",
            ["python", "tests/fixtures/pipeline_stage.py", "--validate", "--fail"],
        )
    result = runner.run_pipeline(case)
    assert result["status"] == "failed"
    assert [stage["status"] for stage in result["stages"].values()] == [
        "failed",
        "blocked",
        "blocked",
    ]
    assert result["stages"]["bronze_to_silver"]["accepted_manifest"] is None


def test_timeout_returns_failure_without_waiting_for_sleep(case):
    settings = yaml.safe_load(Path(case.config).read_text(encoding="utf-8"))
    # Leave time for Python imports so the timeout targets the sleeping ML job.
    settings["stage_timeout_seconds"] = 5
    settings["stages"]["ml"]["command"] += ["--sleep-seconds", "30"]
    Path(case.config).write_text(yaml.safe_dump(settings), encoding="utf-8")
    started = time.monotonic()
    result = runner.run_pipeline(case)
    assert time.monotonic() - started < 30
    assert result["status"] == "failed"
    assert result["stages"]["ml"]["exit_code"] == 124


@pytest.mark.skipif(
    os.name == "nt",
    reason="Windows SIGTERM is forceful; graceful SIGTERM is tested in Linux Docker",
)
def test_external_sigterm_stops_child_and_publishes_interrupted_summary(case):
    configure(
        case,
        "bronze_to_silver",
        "command",
        [
            "python",
            "tests/fixtures/pipeline_stage.py",
            "--stage",
            "bronze_to_silver",
            "--sleep-seconds",
            "30",
        ],
    )
    command = [
        sys.executable,
        "scripts/run_pipeline.py",
        "--input",
        case.input,
        "--output",
        case.output,
        "--config",
        case.config,
        "--run-id",
        case.run_id,
        "--attempt-id",
        case.attempt_id,
        "--code-sha",
        case.code_sha,
    ]
    log_path = Path(case.config).with_name("interrupt.log")
    with log_path.open("w") as log:
        process = subprocess.Popen(command, stdout=log, stderr=log)
        try:
            marker = (
                Path(
                    attempt_path(
                        case.output, case.run_id, "bronze_to_silver", case.attempt_id
                    )
                )
                / "sleeping.json"
            )
            deadline = time.monotonic() + 15
            while not marker.exists() and time.monotonic() < deadline:
                assert process.poll() is None
                time.sleep(0.05)
            assert marker.exists()
            process.send_signal(signal.SIGTERM)
            assert process.wait(timeout=15) == 130
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
    result = read_json(summary_path(case))
    assert result["status"] == "interrupted"
    assert result["stages"]["bronze_to_silver"]["status"] == "interrupted"
    assert result["stages"]["ml"]["status"] == "blocked"


@pytest.fixture
def cloud_harness(case, monkeypatch):
    """Keep outputs local and simulate only the gcloud command boundary."""
    settings = runner.load_settings(case)
    settings["execution"] = "dataproc"
    settings["scope"] = "mock_gcloud_commands_only"
    package = Path(case.config).with_name("package.zip")
    package.write_bytes(b"mock package for command-boundary tests")
    settings["python_package"] = file_reference(package.as_posix())
    cloud = {
        "project_id": "test-project",
        "region": "test-region",
        "cluster": "test-cluster",
        "bucket": "test-bucket",
        "service_account": "worker@test-project.iam.gserviceaccount.com",
        "subnet": "test-subnet",
        "machine_type": "test-machine",
        "image_version": "2.2.88-debian12",
        "timeout_seconds": 10,
        "max_age_seconds": 1200,
        "max_idle_seconds": 300,
        "absence_checks": 2,
        "absence_poll_seconds": 0,
        "workers": 0,
        "initialization_action": {"uri": "gs://test/install.sh"},
        "dependency_lock": {"uri": "gs://test/common.txt"},
        "timing_basis": "test_only_not_cloud_pilot",
    }
    settings["cloud"] = cloud
    for name, stage in settings["stages"].items():
        stage["job"] = {"uri": f"gs://test/{name}.py"}
    monkeypatch.setattr(runner, "load_settings", lambda _: deepcopy(settings))
    real_execute = runner.execute
    state = {"present": False, "owner": None, "calls": [], "jobs": []}

    def fake_execute(command, log, timeout):
        if command[0] != "gcloud":
            return real_execute(command, log, timeout)
        state["calls"].append(command)
        log = Path(log)
        log.parent.mkdir(parents=True, exist_ok=True)
        if command[2] == "clusters":
            operation = command[3]
            if operation == "list":
                payload = (
                    [
                        {
                            "clusterName": cloud["cluster"],
                            "labels": {"owner": state["owner"]},
                        }
                    ]
                    if state["present"]
                    else []
                )
                log.write_text(json.dumps(payload), encoding="utf-8")
                return 0
            if operation == "create":
                labels = next(item for item in command if item.startswith("--labels="))
                state["owner"] = labels.split("owner=", 1)[1]
                state["present"] = True
                log.write_text("{}", encoding="utf-8")
                return 1 if state.get("create_fail") else 0
            if operation == "delete":
                if not state.get("delete_fail"):
                    state["present"] = False
                return 1 if state.get("delete_fail") else 0
            raise AssertionError(command)
        name = Path(command[5]).stem
        state["jobs"].append(name)
        if state.get("interrupt_stage") == name:
            raise KeyboardInterrupt
        arguments = command[command.index("--") + 1 :]
        arguments[arguments.index("--config") + 1] = settings["stages"][name]["config"][
            "uri"
        ]
        # The command boundary is remote; its marker stage still executes locally.
        for flag in ("--config-uri", "--shared-config-uri", "--storage"):
            if flag in arguments:
                index = arguments.index(flag)
                del arguments[index : index + 2]
        prefix = [sys.executable, "tests/fixtures/pipeline_stage.py", "--stage", name]
        if state.get("fail_stage") == name:
            prefix.append("--fail")
        code = real_execute(prefix + arguments, log, timeout)
        log.write_text(
            json.dumps({"reference": {"jobId": f"mock-{name}"}}), encoding="utf-8"
        )
        if name == "ml" and state.get("expire"):
            state["present"] = False
        return code

    monkeypatch.setattr(runner, "execute", fake_execute)
    return case, settings, state


@pytest.mark.parametrize("failure", [None, "analytics", "ml", "interrupt"])
def test_one_cluster_cleanup_success_failure_and_interruption(cloud_harness, failure):
    args, settings, state = cloud_harness
    if failure == "interrupt":
        state["interrupt_stage"] = "ml"
    else:
        state["fail_stage"] = failure
    result = runner.run_pipeline(args)
    assert result["status"] == (
        "completed"
        if failure is None
        else "interrupted" if failure == "interrupt" else "failed"
    )
    assert state["jobs"] == list(runner.STAGES)
    assert result["cleanup"]["status"] == "absent"
    assert not state["present"]
    creates = [cmd for cmd in state["calls"] if cmd[3] == "create"]
    deletes = [cmd for cmd in state["calls"] if cmd[3] == "delete"]
    assert len(creates) == len(deletes) == 1
    assert "--delete-max-idle=300s" in creates[0]
    assert "--delete-max-age=1200s" in creates[0]
    for command in [cmd for cmd in state["calls"] if cmd[2] == "jobs"]:
        assert any(item.startswith("--py-files=") for item in command)
        assert any(item.startswith("--files=") for item in command)
        arguments = command[command.index("--") + 1 :]
        assert arguments[arguments.index("--config") + 1] == "pipeline_stage.yaml"
        if any("stage=ml" in part for part in command):
            assert arguments[arguments.index("--storage") + 1] == "gcs"
            assert (
                arguments[arguments.index("--config-uri") + 1]
                == settings["stages"]["ml"]["config"]["uri"]
            )


@pytest.mark.parametrize(
    "condition", ["delete_fail", "expire", "create_fail", "preexisting"]
)
def test_cleanup_problems_and_existing_cluster_never_report_success(
    cloud_harness, condition
):
    args, _, state = cloud_harness
    if condition == "preexisting":
        state.update(present=True, owner="another-operator")
    else:
        state[condition] = True
    result = runner.run_pipeline(args)
    assert result["status"] == "failed"
    if condition == "delete_fail":
        assert result["cleanup"]["status"] == "failed"
        assert result["cleanup"]["manual_cleanup"]["cluster"] == "test-cluster"
    elif condition == "expire":
        assert result["cleanup"]["unexpected_absence"] is True
    elif condition == "create_fail":
        assert state["jobs"] == []
        assert result["cleanup"]["status"] == "absent"
    else:
        assert not any(cmd[3] in {"create", "delete"} for cmd in state["calls"])
        assert state["present"] and state["owner"] == "another-operator"


def test_unsafe_cluster_name_rejected_before_cloud_commands(case):
    settings = runner.load_settings(case)
    settings["cloud"] = {
        key: "test"
        for key in (
            "project_id",
            "region",
            "cluster",
            "bucket",
            "service_account",
            "subnet",
            "machine_type",
            "image_version",
            "timing_basis",
        )
    }
    settings["cloud"]["cluster"] = "../unsafe"
    with pytest.raises(ValueError, match="unsafe cluster"):
        runner.check_cloud_settings(settings, case)


@pytest.mark.parametrize("local_roots", [True, False])
def test_cloud_preflight_rejects_local_paths_or_unconfigured_shared_resources(
    case, monkeypatch, local_roots
):
    settings = yaml.safe_load(Path(case.config).read_text(encoding="utf-8"))
    settings.update(execution="dataproc", cloud={})
    shared_path = Path(case.config).with_name("unconfigured-project.yaml")
    shared_path.write_text(
        "cloud: {project_id: null, region: null, gcs_bucket: null}\n", encoding="utf-8"
    )
    settings["shared_config"] = shared_path.as_posix()
    Path(case.config).write_text(yaml.safe_dump(settings), encoding="utf-8")
    if not local_roots:
        case.input, case.output = "gs://test/input.json", "gs://test/output"

    def no_network(*_):
        pytest.fail("preflight must reject missing cloud settings before remote I/O")

    monkeypatch.setattr(runner, "checked_reference", no_network)
    monkeypatch.setattr(runner, "read_json", no_network)
    with pytest.raises(
        ValueError, match="GCS URIs" if local_roots else "not configured"
    ):
        runner.run_pipeline(case)
