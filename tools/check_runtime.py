#!/usr/bin/env python3
"""Acceptance driver for PR-2: calls the actual offline Rust/native pipeline."""
from __future__ import annotations
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EXE = Path(os.environ.get("DHE_BINARY", ROOT / "target/debug/dhe"))
CONFIG = Path(os.environ.get("DHE_RUNTIME", ROOT / "runtime.local.json"))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def call(args, *, config=CONFIG, success=True, same_pid_namespace=False):
    prefix = ["unshare", "-Urpf"] if same_pid_namespace else []
    result = subprocess.run([*prefix, str(EXE), "--runtime", str(config), "--offline", *map(str, args)],
                            cwd=ROOT, text=True, capture_output=True)
    if success and result.returncode:
        raise AssertionError(result.stderr)
    if not success and not result.returncode:
        raise AssertionError("Expected rejection: " + " ".join(map(str, args)))
    return json.loads(result.stdout if success else result.stderr)


def main():
    global EXE
    checks = {}
    with tempfile.TemporaryDirectory(prefix="dhe-runtime-") as temporary:
        work = Path(temporary)
        frozen = work / "dhe"
        shutil.copy2(EXE, frozen)
        EXE = frozen
        executable_sha256 = digest(EXE)
        fixture = work / "fixture"
        shutil.copytree(ROOT / "fixtures/foundation/runtime", fixture)
        job = fixture / "job.json"
        run = lambda out, **kw: call(["run", "--job", job, "--output", work / out], **kw)
        checks["outbound_denied_in_parent_and_child"] = call(["offline-probe"])
        checks["runtime_inventory"] = call(["manifest", "verify"])
        first, second = run("first"), run("second")
        assert first["run_id"] == second["run_id"]
        assert first["outputs"] == second["outputs"]
        checks["two_offline_runs_identical_sorted_content"] = first["outputs"]
        checks["physical_parquet_and_manifest_verified"] = call(["manifest", "verify", "--input", work / "first/manifest.json"])
        checks["immutable_output_rejected"] = run("first", success=False)
        # Each child is PID 1 in its own user/PID namespace. This reproduces the
        # collision that a PID-only staging directory cannot prevent.
        with ThreadPoolExecutor(max_workers=3) as pool:
            simultaneous = list(pool.map(lambda i: run(f"parallel-{i}", same_pid_namespace=True), range(3)))
        assert all(r["run_id"] == first["run_id"] and r["outputs"] == first["outputs"] for r in simultaneous)
        checks["same_pid_parallel_staging_isolated"] = {"runs": 3, "outputs_equal": True}

        rows = json.loads((fixture / "area.json").read_text())
        rows[0]["area_name"] += " changed"
        (fixture / "area.json").write_text(json.dumps(rows))
        checks["changed_source_rejected"] = run("stale", success=False)
        checks["dependent_manifest_invalidated"] = call(["manifest", "verify", "--input", work / "first/manifest.json"], success=False)
        j = json.loads(job.read_text())
        j["assets"][0]["receipt"]["sha256"] = digest(fixture / "area.json")
        job.write_text(json.dumps(j))
        changed = run("changed")
        assert changed["run_id"] != first["run_id"]
        assert changed["outputs"][0]["content_sha256"] != first["outputs"][0]["content_sha256"]
        checks["updated_input_creates_new_content_identity"] = changed["outputs"]

        config = json.loads(CONFIG.read_text())
        incompatible = deepcopy(config)
        incompatible["spatial"]["version"] = "0.0.0-incompatible"
        path = work / "incompatible.json"
        path.write_text(json.dumps(incompatible))
        checks["incompatible_extension_rejected"] = call(["manifest", "verify"], config=path, success=False)
        missing_grid = deepcopy(config)
        missing_grid["proj_grids"] = [{"path": str(work / "missing-grid.tif"), "sha256": "0" * 64}]
        path = work / "missing-grid.json"
        path.write_text(json.dumps(missing_grid))
        checks["missing_grid_rejected"] = call(["manifest", "verify"], config=path, success=False)

        j["assets"][0]["receipt"]["reuse_status"] = "prohibited"
        job.write_text(json.dumps(j))
        checks["prohibited_reuse_rejected"] = run("prohibited", success=False)
        assert not (work / "prohibited").exists()
        assert not list(work.glob(".dhe-staging-*"))
        checks["failed_runs_publish_no_partial_outputs"] = True

        invalid = work / "duplicate.json"
        invalid.write_text('{"schema_version":"0.1.0","schema_version":"0.1.0"}')
        checks["duplicate_json_member_rejected"] = call(["contracts", "validate", "--input", invalid], success=False)
    result = {"slice_id": "TRACK-00-PR-2", "status": "passed", "checks": checks,
              "check_count": len(checks), "executable_sha256": executable_sha256}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
