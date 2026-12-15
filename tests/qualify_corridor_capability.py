#!/usr/bin/env python3
"""Replay a frozen native mixed-source/synthetic-capability admission control.

The candidate must have previously qualified native graph and source bundles.
No source is downloaded, modified or relabelled by this regression driver.
"""
import argparse
import json
from pathlib import Path
import subprocess

from qualify_connectivity_report import ROOT, read, save, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("binary", "runtime", "job", "work-dir"):
        parser.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    job = read(args.job)
    assert job["operation"] == "corridor-analyse"
    assert job["parameters"]["route"]["mode"] == "native_osrm"
    assert job["parameters"]["temporal_alignment"] == "mixed_vintage_documented_scenario"
    capability = next(a for a in job["assets"] if a["role"] == "capability")
    assert capability["receipt"]["access_status"] == "synthetic"
    assert any(s["access_status"] != "synthetic" for d in job["dependencies"]
               for s in read(d["path"])["tables"]["source_release"]["rows"])
    binary_hash = sha(args.binary)
    command = [str(args.binary.resolve()), "--runtime", str(args.runtime.resolve()),
               "--offline", "corridor", "analyse", "--job", str(args.job.resolve()),
               "--output", str(work / "candidate")]
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    (work / "stdout.log").write_text(result.stdout)
    (work / "stderr.log").write_text(result.stderr)
    assert sha(args.binary) == binary_hash
    assert result.returncode != 0, "Synthetic capability incorrectly qualified mixed real-source analysis"
    assert "synthetic capability cannot qualify a non-synthetic analysis" in result.stderr
    assert not (work / "candidate").exists(), "Rejected candidate published a partial result"
    receipt = {"status": "passed", "checks_passed": 1, "command": command,
               "binary_sha256": binary_hash, "job_sha256": sha(args.job),
               "expected_error": "synthetic capability cannot qualify a non-synthetic analysis",
               "candidate_exit_code": result.returncode, "partial_output": False}
    save(work / "qualification.json", receipt)
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
