"""Run Silver, analytics, ML and optional local serving with validated handoffs."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid

import yaml

from common.manifest import (
    validate_artifacts,
    validate_manifest,
    validate_stage_metadata,
)
from common.storage import (
    attempt_path,
    file_reference,
    read_json,
    reserve_attempt,
    write_json,
)


STAGES = ("bronze_to_silver", "analytics", "ml")


def checked_reference(value):
    """A configured checksum is a requirement, not a substitute for reading bytes."""
    uri = value["uri"] if isinstance(value, dict) else str(value)
    actual = file_reference(uri)
    if isinstance(value, dict):
        if value.get("sha256") != actual["sha256"] or (
            "bytes" in value and value["bytes"] != actual["bytes"]
        ):
            raise ValueError(f"checksum/size mismatch: {uri}")
    return actual


def command_prefix(value):
    if (
        not isinstance(value, list)
        or not value
        or any(not isinstance(item, str) or not item for item in value)
    ):
        raise ValueError("commands must be nonempty argument lists, not shell strings")
    return [
        sys.executable if item == "python" and index == 0 else item
        for index, item in enumerate(value)
    ]


def execute(command, log, timeout):
    """Bound one child process; stop its process group on timeout/interruption."""
    log = Path(log)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb") as stdout, log.with_suffix(".stderr.log").open("wb") as stderr:
        try:
            process = subprocess.Popen(
                command,
                stdout=stdout,
                stderr=stderr,
                start_new_session=os.name != "nt",
                creationflags=(
                    subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
                ),
            )
        except OSError as exc:
            stderr.write(str(exc).encode("utf-8"))
            return 127
        try:
            return process.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            if process.poll() is None:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                        timeout=10,
                    )
                else:
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    if os.name == "nt":
                        process.kill()
                    else:
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
            if isinstance(exc, KeyboardInterrupt):
                raise
            return 124


def load_settings(args):
    attempt_path(args.output, args.run_id, "pipeline", args.attempt_id)
    settings = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    if settings.get("execution") not in {"local", "dataproc"}:
        raise ValueError("execution must be local or dataproc")
    if set(settings["stages"]) not in (set(STAGES), {*STAGES, "serving"}):
        raise ValueError("requires Silver, analytics and ML, with optional serving")
    if "serving" in settings["stages"] and settings["execution"] != "local":
        raise ValueError("serving integration currently requires local execution")
    if settings["execution"] == "dataproc":
        if not args.input.startswith("gs://") or not args.output.startswith("gs://"):
            raise ValueError("Dataproc input manifest and output must be GCS URIs")
        shared = yaml.safe_load(
            Path(settings["shared_config"]).read_text(encoding="utf-8")
        )["cloud"]
        cloud = settings["cloud"]
        for key, shared_key in (
            ("project_id", "project_id"),
            ("region", "region"),
            ("bucket", "gcs_bucket"),
        ):
            if not shared.get(shared_key):
                raise ValueError(f"shared cloud.{shared_key} is not configured")
            if key in cloud and cloud[key] != shared[shared_key]:
                raise ValueError(f"cloud.{key} differs from shared config")
            cloud[key] = shared[shared_key]
        source = read_json(args.input)
        raw_files = source.get("output_checksums") or [source["source"]]
        if any(not ref["uri"].startswith("gs://") for ref in raw_files):
            raise ValueError("Dataproc raw sources must resolve to GCS URIs")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.code_sha):
        raise ValueError("--code-sha must be a full Git SHA")
    for key in ("stage_timeout_seconds", "validator_timeout_seconds"):
        if type(settings[key]) is not int or settings[key] <= 0:
            raise ValueError(f"{key} must be a positive integer")
    for stage in settings["stages"].values():
        stage["config"] = checked_reference(stage["config"])
        stage["files"] = [checked_reference(item) for item in stage.get("files", [])]
        command_prefix(stage["validator"])
        if (
            not isinstance(stage.get("contract_version"), str)
            or not stage["contract_version"]
        ):
            raise ValueError("each stage needs its contract_version")
        if settings["execution"] == "local":
            command_prefix(stage["command"])
        else:
            stage["job"] = checked_reference(stage["job"])
    settings["python_package"] = (
        checked_reference(args.python_package) if args.python_package else None
    )
    if settings["execution"] == "dataproc":
        check_cloud_settings(settings, args)
    elif str(args.output).startswith("gs://"):
        raise ValueError("local execution needs a local output root")
    return settings


def check_cloud_settings(settings, args):
    cloud = settings["cloud"]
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
    ):
        if not isinstance(cloud.get(key), str) or not cloud[key].strip():
            raise ValueError(f"cloud.{key} is required")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,49}[a-z0-9]", cloud["cluster"]):
        raise ValueError("unsafe cluster name")
    for value in (args.run_id, args.attempt_id):
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", value):
            raise ValueError("cloud run/attempt IDs must be valid label values")
    for key in (
        "timeout_seconds",
        "max_age_seconds",
        "max_idle_seconds",
        "absence_checks",
    ):
        if type(cloud.get(key)) is not int or cloud[key] <= 0:
            raise ValueError(f"cloud.{key} must be a positive integer")
    if cloud["max_idle_seconds"] < 300 or cloud["max_age_seconds"] < 600:
        raise ValueError("cloud idle/max-age safety limits are too short")
    if (
        type(cloud.get("absence_poll_seconds")) is not int
        or not 0 <= cloud["absence_poll_seconds"] <= 30
    ):
        raise ValueError("invalid cloud absence polling interval")
    if type(cloud.get("workers")) is not int or cloud["workers"] not in (0, 2):
        raise ValueError(
            "this project supports single-node smoke or two-worker clusters"
        )
    cloud["initialization_action"] = checked_reference(cloud["initialization_action"])
    cloud["dependency_lock"] = checked_reference(cloud["dependency_lock"])
    refs = [
        settings["python_package"],
        cloud["initialization_action"],
        cloud["dependency_lock"],
    ]
    for stage in settings["stages"].values():
        refs += [stage["job"], stage["config"], *stage["files"]]
    if not args.output.startswith("gs://") or any(
        not ref or not ref["uri"].startswith("gs://") for ref in refs
    ):
        raise ValueError(
            "Dataproc needs GCS output and pinned GCS package/job/config/dependencies"
        )
    if not any(
        ref["uri"].endswith("/project.yaml")
        for ref in settings["stages"][STAGES[0]]["files"]
    ):
        raise ValueError("Silver must distribute the shared project.yaml")


def cluster_command(cloud, *arguments):
    return [
        "gcloud",
        "dataproc",
        "clusters",
        *arguments,
        f"--project={cloud['project_id']}",
        f"--region={cloud['region']}",
        "--quiet",
        "--format=json",
    ]


def list_cluster(cloud, logs, suffix):
    log = logs / f"cluster-list-{suffix}.log"
    code = execute(
        cluster_command(cloud, "list", f"--filter=clusterName={cloud['cluster']}"),
        log,
        cloud["timeout_seconds"],
    )
    if code:
        raise RuntimeError(f"cannot verify cluster state; exit={code}, log={log}")
    clusters = json.loads(log.read_text(encoding="utf-8"))
    return [item for item in clusters if item.get("clusterName") == cloud["cluster"]]


def create_cluster(cloud, owner, run_id, attempt_id, logs, state):
    if list_cluster(cloud, logs, "before"):
        raise FileExistsError(
            "cluster already exists; this runner will not adopt or delete it"
        )
    command = cluster_command(cloud, "create", cloud["cluster"])
    command += [
        f"--labels=project=ecommerce-bigdata,run_id={run_id},"
        f"attempt_id={attempt_id},owner={owner}",
        f"--delete-max-idle={cloud['max_idle_seconds']}s",
        f"--delete-max-age={cloud['max_age_seconds']}s",
        f"--image-version={cloud['image_version']}",
        f"--bucket={cloud['bucket']}",
        f"--service-account={cloud['service_account']}",
        f"--subnet={cloud['subnet']}",
        "--no-address",
        "--scopes=cloud-platform",
        f"--master-machine-type={cloud['machine_type']}",
        f"--initialization-actions={cloud['initialization_action']['uri']}",
        f"--metadata=requirements_uri={cloud['dependency_lock']['uri']}",
    ]
    if cloud["workers"] == 0:
        command.append("--single-node")
    else:
        command += ["--num-workers=2", f"--worker-machine-type={cloud['machine_type']}"]
    state["attempted"] = True
    code = execute(command, logs / "cluster-create.log", cloud["timeout_seconds"])
    if code:
        raise RuntimeError(f"cluster creation failed; exit={code}")
    clusters = list_cluster(cloud, logs, "created")
    if not clusters or clusters[0].get("labels", {}).get("owner") != owner:
        raise RuntimeError("created cluster ownership/absence check failed")
    state["ready"] = True


def cleanup_cluster(cloud, owner, logs):
    """Never delete a cluster without this invocation's random ownership label."""
    clusters = list_cluster(cloud, logs, "cleanup")
    if not clusters:
        return {"status": "absent_before_cleanup", "unexpected_absence": True}
    if clusters[0].get("labels", {}).get("owner") != owner:
        raise RuntimeError(
            "cluster belongs to another invocation; manual review required"
        )
    code = execute(
        cluster_command(cloud, "delete", cloud["cluster"]),
        logs / "cluster-delete.log",
        cloud["timeout_seconds"],
    )
    for index in range(cloud["absence_checks"]):
        if not list_cluster(cloud, logs, f"after-{index}"):
            return {"status": "absent", "delete_exit_code": code}
        if index + 1 < cloud["absence_checks"]:
            time.sleep(cloud["absence_poll_seconds"])
    raise RuntimeError(f"cluster still exists after delete; exit={code}; notify M1/M3")


def validate_stage(reference, name, stage, args, upstream, package, logs, settings):
    reference = checked_reference(reference)
    manifest = read_json(reference["uri"])
    validate_stage_metadata(manifest)
    if name == STAGES[0]:
        validate_manifest(manifest)
    for key, expected in (
        ("stage", name),
        ("run_id", args.run_id),
        ("code_sha", args.code_sha),
        ("contract_version", stage["contract_version"]),
        ("config", stage["config"]),
        ("python_package", package),
    ):
        if manifest.get(key) != expected:
            raise ValueError(f"{name}: {key} differs from requested provenance")
    if manifest["input_manifests"] != [upstream]:
        raise ValueError(f"{name}: input manifest checksum/URI differs")
    expected_output = attempt_path(
        args.output, args.run_id, name, manifest["attempt_id"]
    )
    if (
        manifest["output_uri"] != expected_output
        or reference["uri"] != expected_output + "/manifest.json"
    ):
        raise ValueError(
            f"{name}: manifest/output must use the accepted run/stage/attempt namespace"
        )
    if any(ref not in manifest["input_sources"] for ref in stage["files"]):
        raise ValueError(f"{name}: distributed file provenance is missing")
    for item in manifest["output_checksums"]:
        inside_attempt = item["uri"].startswith(expected_output + "/")
        if not expected_output.startswith("gs://"):
            inside_attempt = (
                Path(item["uri"])
                .resolve()
                .is_relative_to(Path(expected_output).resolve())
            )
        elif ".." in item["uri"].split("/"):
            inside_attempt = False
        if not inside_attempt:
            raise ValueError(f"{name}: output checksum is outside its attempt")
    validate_artifacts(manifest)
    code = execute(
        command_prefix(stage["validator"]) + ["--manifest", reference["uri"]],
        logs / f"{name}-validator.log",
        settings["validator_timeout_seconds"],
    )
    if code:
        raise RuntimeError(f"{name}: owner validator failed; exit={code}")
    return reference, manifest


def stage_command(name, stage, inputs, upstream, args, settings):
    command = (
        command_prefix(stage["command"]) if settings["execution"] == "local" else []
    )
    config_path = stage["config"]["uri"]
    if settings["execution"] == "dataproc":
        cloud = settings["cloud"]
        distributed = [stage["config"], *stage["files"]]
        names = [ref["uri"].rsplit("/", 1)[-1] for ref in distributed]
        if len(set(names)) != len(names):
            raise ValueError("distributed config basenames must be distinct")
        command = [
            "gcloud",
            "dataproc",
            "jobs",
            "submit",
            "pyspark",
            stage["job"]["uri"],
            f"--cluster={cloud['cluster']}",
            f"--project={cloud['project_id']}",
            f"--region={cloud['region']}",
            f"--py-files={settings['python_package']['uri']}",
            "--files=" + ",".join(ref["uri"] for ref in distributed),
            f"--labels=project=ecommerce-bigdata,run_id={args.run_id},"
            f"attempt_id={args.attempt_id},stage={name}",
            "--format=json",
            "--quiet",
            "--",
        ]
        config_path = names[0]
    command += [
        "--input",
        *inputs,
        "--input-manifest",
        upstream["uri"],
        "--output",
        args.output,
        "--config",
        config_path,
        "--run-id",
        args.run_id,
        "--attempt-id",
        args.attempt_id,
        "--code-sha",
        args.code_sha,
    ]
    if settings["python_package"]:
        command += ["--python-package", settings["python_package"]["uri"]]
    if settings["execution"] == "dataproc" and name == STAGES[0]:
        shared = next(
            ref for ref in stage["files"] if ref["uri"].endswith("/project.yaml")
        )
        command += [
            "--config-uri",
            stage["config"]["uri"],
            "--shared-config-uri",
            shared["uri"],
        ]
    if settings["execution"] == "dataproc" and name == "ml":
        command += ["--storage", "gcs", "--config-uri", stage["config"]["uri"]]
    return command


def run_pipeline(args):
    started = time.monotonic()
    settings = load_settings(args)
    stage_names = (*STAGES, "serving") if "serving" in settings["stages"] else STAGES
    source_ref = checked_reference(args.input)
    source = read_json(args.input)
    if source.get("status") != "completed":
        raise ValueError("source selection/Bronze manifest must be completed")
    raw_files = source.get("output_checksums") or [source["source"]]
    for ref in raw_files:
        checked_reference(ref)
    previous = read_json(args.reuse_summary) if args.reuse_summary else None
    if previous and previous.get("run_id") != args.run_id:
        raise ValueError("reuse-summary must belong to the same run_id")
    output = attempt_path(args.output, args.run_id, "pipeline", args.attempt_id)
    reserve_attempt(output)
    logs = (
        Path(
            output
            if settings["execution"] == "local"
            else attempt_path(
                "artifacts/pipeline-logs", args.run_id, "pipeline", args.attempt_id
            )
        )
        / "logs"
    )
    logs.mkdir(parents=True, exist_ok=True)
    summary = {
        "status": "running",
        "run_id": args.run_id,
        "attempt_id": args.attempt_id,
        "code_sha": args.code_sha,
        "execution": settings["execution"],
        "scope": settings["scope"],
        "config": file_reference(args.config),
        "input_manifest": source_ref,
        "runner": file_reference("scripts/run_pipeline.py"),
        "reuse_summary": (
            file_reference(args.reuse_summary) if args.reuse_summary else None
        ),
        "python_package": settings["python_package"],
        "output_uri": output,
        "logs": logs.as_posix(),
        "stages": {
            name: {"status": "blocked", "exit_code": None, "accepted_manifest": None}
            for name in stage_names
        },
        "cleanup": {"status": "not_needed"},
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    cloud = settings.get("cloud") if settings["execution"] == "dataproc" else None
    owner = uuid.uuid4().hex
    cluster_state = {"attempted": False, "ready": False}
    active = None
    silver_manifest = silver_ref = None
    ml_manifest = ml_ref = None
    try:
        for name in stage_names:
            if name != STAGES[0] and silver_ref is None:
                continue
            if name == "serving" and ml_ref is None:
                continue
            active = summary["stages"][name]
            active["status"] = "running"
            stage_started = time.monotonic()
            stage = settings["stages"][name]
            active["definition"] = stage
            upstream = source_ref if name == STAGES[0] else silver_ref
            if name == "serving":
                upstream = ml_ref
            try:
                prior_stage = previous["stages"].get(name, {}) if previous else {}
                reused = prior_stage.get("accepted_manifest")
                if reused:
                    if prior_stage["status"] not in {
                        "completed",
                        "reused",
                    }:
                        raise ValueError(
                            f"{name}: only accepted completed stages can be reused"
                        )
                    if prior_stage.get("definition") != stage:
                        raise ValueError(
                            f"{name}: stage command/config definition changed"
                        )
                    ref, manifest = validate_stage(
                        reused,
                        name,
                        stage,
                        args,
                        upstream,
                        settings["python_package"],
                        logs,
                        settings,
                    )
                    active.update(status="reused", exit_code=None)
                else:
                    if cloud and not cluster_state["ready"]:
                        if cluster_state["attempted"]:
                            raise RuntimeError(
                                "cluster creation failed; no job can be submitted"
                            )
                        summary["cluster"] = {
                            "name": cloud["cluster"],
                            "owner": owner,
                            "settings": cloud,
                        }
                        create_cluster(
                            cloud,
                            owner,
                            args.run_id,
                            args.attempt_id,
                            logs,
                            cluster_state,
                        )
                    inputs = (
                        [item["uri"] for item in raw_files]
                        if name == STAGES[0]
                        else [silver_manifest["output_uri"] + "/silver"]
                    )
                    if name == "serving":
                        # The owner resolves versioned top-K/fallback from this
                        # exact accepted ML receipt, without training again.
                        inputs = [ml_manifest["output_uri"]]
                    command = stage_command(
                        name, stage, inputs, upstream, args, settings
                    )
                    log = logs / f"{name}.log"
                    active["exit_code"] = execute(
                        command, log, settings["stage_timeout_seconds"]
                    )
                    if cloud:
                        active["job_id"] = None
                        try:
                            active["job_id"] = json.loads(
                                log.read_text(encoding="utf-8")
                            )["reference"]["jobId"]
                        except (ValueError, KeyError):
                            if active["exit_code"] == 0:
                                raise ValueError(
                                    "successful job submission has no job ID"
                                )
                    if active["exit_code"]:
                        raise RuntimeError(
                            f"stage command failed; exit={active['exit_code']}"
                        )
                    manifest_uri = (
                        attempt_path(args.output, args.run_id, name, args.attempt_id)
                        + "/manifest.json"
                    )
                    ref, manifest = validate_stage(
                        manifest_uri,
                        name,
                        stage,
                        args,
                        upstream,
                        settings["python_package"],
                        logs,
                        settings,
                    )
                    active["status"] = "completed"
                active.update(
                    accepted_manifest=ref,
                    output_uri=manifest["output_uri"],
                    counts=manifest["counts"],
                )
                if name == STAGES[0]:
                    silver_ref, silver_manifest = ref, manifest
                elif name == "ml":
                    ml_ref, ml_manifest = ref, manifest
            except Exception as exc:
                # A stage I/O/validator failure must not suppress its sibling.
                active.update(status="failed", error=str(exc))
            finally:
                active["duration_seconds"] = time.monotonic() - stage_started
    except KeyboardInterrupt:
        summary["status"] = "interrupted"
        if active is not None and active["status"] == "running":
            active["status"] = "interrupted"
    except Exception as exc:
        summary.update(status="failed", error=str(exc))
    finally:
        if cloud and cluster_state["attempted"]:
            try:
                summary["cleanup"] = cleanup_cluster(cloud, owner, logs)
            except Exception as exc:
                summary["cleanup"] = {
                    "status": "failed",
                    "error": str(exc),
                    "manual_cleanup": {
                        "project": cloud["project_id"],
                        "region": cloud["region"],
                        "cluster": cloud["cluster"],
                    },
                }
                print(
                    f"CLEANUP FAILED: notify M1/M3: {summary['cleanup']}",
                    file=sys.stderr,
                )
        if summary["status"] == "running":
            passed = all(
                stage["status"] in {"completed", "reused"}
                for stage in summary["stages"].values()
            )
            cleanup_ok = summary["cleanup"]["status"] in {"not_needed", "absent"}
            summary["status"] = "completed" if passed and cleanup_ok else "failed"
        summary["duration_seconds"] = time.monotonic() - started
        write_json(output + "/pipeline_summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", required=True, help="completed raw-selection/Bronze manifest"
    )
    parser.add_argument("--output", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--attempt-id", required=True)
    parser.add_argument("--code-sha", required=True)
    parser.add_argument("--python-package")
    parser.add_argument(
        "--reuse-summary",
        help="explicitly reuse validated accepted stages; rerun the others",
    )
    args = parser.parse_args(argv)

    def interrupted(*_):
        raise KeyboardInterrupt

    previous_handler = signal.signal(signal.SIGTERM, interrupted)
    try:
        summary = run_pipeline(args)
        print(f"{summary['status']}: {summary['output_uri']}/pipeline_summary.json")
        return (
            0
            if summary["status"] == "completed"
            else 130 if summary["status"] == "interrupted" else 1
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RuntimeError,
        yaml.YAMLError,
    ) as exc:
        print(f"Pipeline preflight/publication failed: {exc}", file=sys.stderr)
        return 1
    finally:
        signal.signal(signal.SIGTERM, previous_handler)


if __name__ == "__main__":
    sys.exit(main())
