"""Prepare and execute one immutable, serial E2 campaign from the host.

No model code, production configuration, user processes or power settings change.
Use --prepare-only before committing the helpers; execute after their commit.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import time
import zipfile


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def publish(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def identity(path):
    payload = Path(path).read_bytes()
    return {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)}


def capture(command, cwd=None):
    return subprocess.check_output(
        command, cwd=cwd, text=True, encoding="utf-8"
    ).strip()


def host_state():
    script = """
    @{
      cpu = @(Get-CimInstance Win32_Processor | Select-Object Name,
        NumberOfCores,NumberOfLogicalProcessors,LoadPercentage);
      memory = (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory;
      battery = @(Get-CimInstance Win32_Battery |
        Select-Object BatteryStatus,EstimatedChargeRemaining);
      power_scheme = (powercfg /getactivescheme | Out-String).Trim();
      os = (Get-CimInstance Win32_OperatingSystem).Caption;
      free_disk_bytes = (Get-Volume -DriveLetter C).SizeRemaining
    } | ConvertTo-Json -Depth 5 -Compress
    """
    state = json.loads(capture(["powershell", "-NoProfile", "-Command", script]))
    state["docker"] = json.loads(capture(["docker", "info", "--format", "{{json .}}"]))
    state["docker"] = {
        key: state["docker"][key]
        for key in (
            "NCPU",
            "MemTotal",
            "ServerVersion",
            "KernelVersion",
            "OperatingSystem",
        )
    }
    state["recorded_at"] = datetime.now(timezone.utc).isoformat()
    return state


def container_path(path, workspace):
    return "/workspace/" + Path(path).relative_to(workspace).as_posix()


def local_path(uri, workspace):
    prefix = "/workspace/"
    if not uri.startswith(prefix) or ".." in Path(uri).parts:
        raise ValueError(f"Unexpected artifact URI: {uri}")
    return workspace / uri[len(prefix) :]


def prepare(repo, campaign, profile):
    campaign.mkdir(parents=True, exist_ok=False)
    workspace = campaign / "workspace"
    workspace.mkdir()
    archive = campaign / "source.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", "-o", str(archive), profile["source_sha"]],
        cwd=repo,
        check=True,
    )
    with zipfile.ZipFile(archive) as stream:
        stream.extractall(workspace)
    original = repo / profile["reference_workspace"]
    baseline_path = local_path(profile["reference_manifest"], original)
    baseline = read_json(baseline_path)
    if baseline["code_sha"] != profile["source_sha"]:
        raise ValueError("Reference source does not match the preregistered source")
    source = read_json(local_path(baseline["input_manifests"][0]["uri"], original))
    refs = (
        baseline["input_sources"]
        + baseline["output_checksums"]
        + baseline["input_manifests"]
        + [baseline["config"]]
        + baseline["supporting_configs"]
    )
    refs.append({"uri": profile["reference_manifest"], **identity(baseline_path)})
    inventory = []
    for ref in refs:
        src, dst = (local_path(ref["uri"], root) for root in (original, workspace))
        if identity(src) != {key: ref[key] for key in ("sha256", "bytes")}:
            raise ValueError(f"Reference bytes differ: {ref['uri']}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists() and identity(dst) != identity(src):
            raise ValueError(f"Archived source/config differs from H03: {dst}")
        if not dst.exists():
            dst.write_bytes(src.read_bytes())
        if identity(dst) != identity(src):
            raise ValueError("Snapshot copy verification failed")
        inventory.append({"uri": ref["uri"], **identity(dst)})
    bench = workspace / "bench"
    bench.mkdir()
    helpers = [
        "scripts/e2_preparation.py",
        "scripts/run_e2_preparation.py",
        "configs/experiments/e2_preparation_threads.json",
    ]
    for relative, destination in zip(
        helpers, ["e2_preparation.py", "host_runner.py", "profile.json"]
    ):
        (bench / destination).write_bytes((repo / relative).read_bytes())
    publish(
        campaign / "preregistration.json",
        {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "profile": profile,
            "source_archive": identity(archive),
            "helper_identities": {name: identity(repo / name) for name in helpers},
            "snapshot_references": inventory,
            "selected_input_files": len(baseline["input_sources"]),
            "selected_input_bytes": sum(
                ref["bytes"] for ref in baseline["input_sources"]
            ),
            "expected_counts": baseline["counts"],
            "silver_manifest_sha256": baseline["input_manifests"][0]["sha256"],
            "silver_output_uri": source["output_uri"],
            "host": host_state(),
            "peak_ram": "unavailable",
        },
    )
    print(
        f"PREPARED {campaign}: {len(baseline['input_sources'])} input hashes verified",
        flush=True,
    )


def summarize(records, order):
    measured = [row for row in records if row["phase"] == "measured"]
    if [row["arm"] for row in measured] != order:
        raise ValueError("Measured order/count differs from the registered order")
    for row in measured:
        if row["exit_code"] != 0 or not row.get("outputs_equivalent"):
            raise ValueError(
                "A failed or unverified observation cannot enter the summary"
            )
        r, c, w = (
            row[key] for key in ("receipt_duration_s", "stage_call_s", "command_wall_s")
        )
        if not all(math.isfinite(value) for value in (r, c, w)) or not 0 <= r <= c <= w:
            raise ValueError("Invalid timer nesting")
    grouped = {}
    for arm in ("A", "B"):
        selected = [row for row in measured if row["arm"] == arm]
        stats = {"n": len(selected)}
        for field in (
            "receipt_duration_s",
            "stage_call_s",
            "command_wall_s",
            "outside_stage_share",
        ):
            values = [row[field] for row in selected]
            stats[field] = {
                "median": statistics.median(values),
                "min": min(values),
                "max": max(values),
            }
        grouped[arm] = stats
    return {
        "arms": grouped,
        "speedup_stage_call": grouped["A"]["stage_call_s"]["median"]
        / grouped["B"]["stage_call_s"]["median"],
        "speedup_command_wall": grouped["A"]["command_wall_s"]["median"]
        / grouped["B"]["command_wall_s"]["median"],
        "peak_ram": "unavailable",
        "inference": (
            "Descriptive; no statistical significance, equivalence or scalability claim"
        ),
    }


def execute(repo, campaign, profile):
    prereg = read_json(campaign / "preregistration.json")
    if profile != prereg["profile"]:
        raise ValueError("Profile changed after preregistration")
    for relative, expected in prereg["helper_identities"].items():
        if identity(repo / relative) != expected:
            raise ValueError("Helper changed after preregistration; use a new campaign")
    workspace = campaign / "workspace"
    root = local_path(profile["output_root"], workspace)
    if root.exists():
        raise FileExistsError(
            "Campaign already started; never overwrite or silently resume"
        )
    root.mkdir(parents=True)
    logs = campaign / "logs"
    logs.mkdir()
    env = dict(os.environ, RUNTIME_IMAGE=profile["image"])
    image_id = capture(
        ["docker", "image", "inspect", profile["image"], "--format", "{{.Id}}"]
    )
    if image_id != profile["image"]:
        raise ValueError("Runtime image identity mismatch")
    # Ignore unrelated local edits; check committed blobs for these three inputs only.
    helper_commit = capture(["git", "rev-parse", "HEAD"], cwd=repo)
    for relative, expected in prereg["helper_identities"].items():
        committed = subprocess.check_output(
            ["git", "show", f"HEAD:{relative}"], cwd=repo
        )
        if hashlib.sha256(committed).hexdigest() != expected["sha256"]:
            raise ValueError("Commit the frozen helpers before running")
    start_host = host_state()
    if not start_host["battery"] or start_host["battery"][0]["BatteryStatus"] != 2:
        raise ValueError("AC power must be connected before the campaign")
    publish(
        campaign / "execution_identity.json",
        {
            "helper_commit": helper_commit,
            "image": image_id,
            "host": start_host,
            "profile_identity": identity(workspace / "bench/profile.json"),
        },
    )
    for ref in prereg["snapshot_references"]:
        if identity(local_path(ref["uri"], workspace)) != {
            key: ref[key] for key in ("sha256", "bytes")
        }:
            raise ValueError("Frozen input or H03 reference was modified")
    base = [
        "docker",
        "compose",
        "--project-name",
        "e2prep20261121",
        "--file",
        str(workspace / "compose.yaml"),
        "run",
        "--rm",
        "--no-deps",
        "--pull",
        "never",
        "-T",
    ]

    def invoke(name, arm, arguments):
        command = (
            base
            + [
                "-e",
                f"SPARK_MASTER={profile['arms'][arm]}",
                "-e",
                "PYSPARK_SUBMIT_ARGS=--driver-memory 1g pyspark-shell",
                "dev",
                "python",
                "-u",
                "/workspace/bench/e2_preparation.py",
            ]
            + arguments
        )
        log = logs / f"{name}.log"
        print(f"START {name} {profile['arms'][arm]}", flush=True)
        with log.open("x", encoding="utf-8") as stream:
            started_at = datetime.now(timezone.utc).isoformat()
            started = time.perf_counter()
            completed = subprocess.run(
                command, cwd=workspace, env=env, stdout=stream, stderr=subprocess.STDOUT
            )
            wall = time.perf_counter() - started
        publish(
            log.with_suffix(".command.json"),
            {
                "command": command,
                "exit_code": completed.returncode,
                "command_wall_s": wall,
                "started_at": started_at,
            },
        )
        print(f"END {name}: exit={completed.returncode} wall={wall:.3f}s", flush=True)
        return completed.returncode, wall, started_at

    records = []

    def save_records():
        # Append-only journal retains failed commands too.
        with (campaign / "observations.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(records[-1], sort_keys=True) + "\n")

    def verify(name, selected):
        result = root / f"{name}.json"
        paths = [
            container_path(root / "measurements" / f"{row['run_id']}.json", workspace)
            for row in selected
        ]
        code, _, _ = invoke(
            name,
            "B",
            [
                "compare",
                "--profile",
                "/workspace/bench/profile.json",
                "--arm",
                "B",
                "--result",
                container_path(result, workspace),
                "--records",
            ]
            + paths,
        )
        if code or read_json(result)["status"] != "completed":
            raise RuntimeError(
                f"Semantic verification failed: {name}; retain logs, stop"
            )
        for row in selected:
            row["outputs_equivalent"] = True

    def observe(phase, index, arm):
        run_id = f"e2-prep-20261121-{phase}-{index:02d}-{arm.lower()}"
        result = root / "measurements" / f"{run_id}.json"
        code, wall, started_at = invoke(
            run_id,
            arm,
            [
                "run",
                "--profile",
                "/workspace/bench/profile.json",
                "--arm",
                arm,
                "--phase",
                phase,
                "--run-id",
                run_id,
                "--result",
                container_path(result, workspace),
            ],
        )
        row = (
            read_json(result)
            if result.exists()
            else {"run_id": run_id, "phase": phase, "arm": arm}
        )
        row.update(
            order_index=index,
            exit_code=code,
            command_wall_s=wall,
            command_started_at=started_at,
            outputs_equivalent=False,
        )
        if "stage_call_s" in row:
            row["outside_stage_s"] = wall - row["stage_call_s"]
            row["outside_stage_share"] = row["outside_stage_s"] / wall
        records.append(row)
        save_records()
        if code or row.get("status") != "completed":
            raise RuntimeError(f"Failed run {run_id}; no automatic replacement")

    for index, arm in enumerate(profile["warmup_order"], 1):
        observe("warmup", index, arm)
    verify("preflight-equivalence", records)
    print(
        "PREFLIGHT PASS; warmups excluded. Cooldown before measured sequence.",
        flush=True,
    )
    for index, arm in enumerate(profile["measured_order"], 1):
        time.sleep(profile["cooldown_seconds"])
        observe("measured", index, arm)
    verify("all-runs-equivalence", records)
    end_host = host_state()
    publish(campaign / "host_after.json", end_host)
    for key in ("NCPU", "MemTotal", "ServerVersion"):
        if start_host["docker"][key] != end_host["docker"][key]:
            raise ValueError("Docker runtime capacity changed during the campaign")
    if start_host["power_scheme"] != end_host["power_scheme"]:
        raise ValueError("Power scheme changed during the campaign")
    if end_host["battery"][0]["BatteryStatus"] != 2:
        raise ValueError("AC power was disconnected; review campaign validity")
    publish(campaign / "observations.json", records)
    summary = summarize(records, profile["measured_order"])
    summary.update(
        source_sha=profile["source_sha"],
        helper_commit=helper_commit,
        image=image_id,
        output_equivalence="All 10 runs, all 5 tables match H03",
    )
    publish(campaign / "summary.json", summary)
    fields = [
        "phase",
        "arm",
        "order_index",
        "run_id",
        "command_started_at",
        "receipt_duration_s",
        "stage_call_s",
        "command_wall_s",
        "outside_stage_s",
        "outside_stage_share",
        "exit_code",
        "outputs_equivalent",
    ]
    with (campaign / "observations.csv").open(
        "x", newline="", encoding="utf-8"
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)
    print(json.dumps(summary, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", required=True)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    campaign = Path(args.campaign).resolve()
    if not campaign.is_relative_to(repo / "artifacts"):
        parser.error("Campaign must be under this repository's artifacts directory")
    profile = read_json(repo / "configs/experiments/e2_preparation_threads.json")
    if args.prepare_only:
        prepare(repo, campaign, profile)
    else:
        execute(repo, campaign, profile)


if __name__ == "__main__":
    main()
