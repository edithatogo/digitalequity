#!/usr/bin/env python3
"""Bounded native qualification of mixed Track 01 GeoParquet support.

Uses the existing canonical-table command and synthetic source rows only.
Python prepares adversarial inputs; Rust and DuckDB perform all validation.
"""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    binary = output / "dhe-under-test"
    shutil.copy2(args.binary.resolve(), binary)
    runtime = args.runtime.resolve()
    fixture = read(ROOT / "fixtures/connectivity/minimal.json")
    rows = fixture["tables"]["connectivity_observation"]["rows"]
    template = read(ROOT / "fixtures/foundation/runtime/job.json")
    terms = (ROOT / "fixtures/foundation/runtime/terms.txt").resolve()
    cases = []

    def run(name, records, expected_types=None, error=None, dependencies=None):
        raw = output / (name + "-source.json")
        write(raw, records)
        job = deepcopy(template)
        job["parameters"] = {"table": "connectivity_observation"}
        job["dependencies"] = dependencies or []
        asset = job["assets"][0]
        asset.update(path=str(raw), terms_path=str(terms))
        asset["receipt"].update(
            source_release_id="geometry_fixture_" + name,
            source_id="geometry_fixture_" + name,
            asset_uri=str(raw), sha256=sha(raw), terms_sha256=sha(terms),
            observed_start="2026-01-01T00:00:00Z", observed_end="2026-04-01T00:00:00Z",
            reference_period="2026 Q1 synthetic", period_type="quarter", date_precision="quarter",
            native_geography="Synthetic native Point, MultiPolygon and LineString supports",
            attribution="Project-authored synthetic connectivity geometry fixture",
        )
        job_path = output / (name + "-job.json")
        write(job_path, job)
        target = output / name
        completed = subprocess.run(
            [str(binary), "--runtime", str(runtime), "--offline", "run",
             "--job", str(job_path), "--output", str(target)],
            cwd=ROOT, capture_output=True, text=True,
        )
        (output / (name + ".stderr")).write_text(completed.stderr)
        if error:
            assert completed.returncode != 0, (name, "invalid geometry was accepted")
            assert error in completed.stderr, (name, completed.stderr)
            assert not target.exists(), (name, "failed candidate published output")
            detail = {"rejection": error, "published": False}
        else:
            assert completed.returncode == 0, (name, completed.stderr)
            bundle = read(target / "bundle.json")
            table = bundle["tables"]["connectivity_observation"]
            assert table["geo"]["columns"]["geometry"]["geometry_types"] == expected_types
            manifest = read(target / "manifest.json")
            assert manifest["contract_versions"]["shared"] == "0.1.0"
            assert manifest["contract_versions"]["connectivity_observation"] == "0.1.0"
            assert len(manifest["parameters"]["contract_sha256"]) == 64
            verified = subprocess.run(
                [str(binary), "--runtime", str(runtime), "--offline", "manifest", "verify",
                 "--input", str(target / "manifest.json")],
                cwd=ROOT, capture_output=True, text=True,
            )
            assert verified.returncode == 0, (name, verified.stderr)
            detail = {"actual_types": expected_types, "rows": len(table["rows"]),
                      "manifest": "verified"}
        case = {"case": name, "status": "passed", "detail": detail}
        cases.append(case)
        print(json.dumps(case), flush=True)
        return target

    mixed = run("mixed", rows, ["LineString", "MultiPolygon", "Point"])
    run("all_null", [next(r for r in rows if r["evidence_kind"] == "region_aggregate")], [])
    run("empty", [], [])
    bad = deepcopy(rows[0])
    bad["geometry"] = struct.pack("<BIdd", 1, 1, 181.0, -30.0).hex()
    run("outside_extent", [bad], error="out-of-bounds geometry")
    bad = deepcopy(rows[0])
    bad["geometry"] = struct.pack("<BIdd", 1, 1, float("nan"), -30.0).hex()
    run("nonfinite", [bad], error="geometry")

    # Adversarial dependency capsule: preserve all source/terms/artifact bytes,
    # but re-hash a canonical row whose coordinates exceed the valid extent.
    # Admission still has to validate geometry natively; a self-consistent set
    # of untrusted manifest hashes alone does not establish spatial validity.
    forged = output / "forged-dependency"
    shutil.copytree(mixed, forged)
    bundle = read(forged / "bundle.json")
    observations = bundle["tables"]["connectivity_observation"]["rows"]
    target = next(r for r in observations if r["evidence_kind"] == "individual_test")
    target["geometry"] = struct.pack("<BIdd", 1, 1, 181.0, -30.0).hex()
    manifest = read(forged / "manifest.json")
    content = json.dumps(observations, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    entry = next(e for e in manifest["outputs"] if e["table"] == "connectivity_observation")
    entry["content_sha256"] = hashlib.sha256(content).hexdigest()
    bundle["tables"]["run_manifest"]["rows"] = [manifest]
    write(forged / "bundle.json", bundle)
    write(forged / "manifest.json", manifest)
    run("invalid_dependency", [rows[0]], error="dependency contains invalid or mislabelled canonical geometry",
        dependencies=[{"path": str(forged / "bundle.json"), "sha256": sha(forged / "bundle.json")}])
    write(output / "qualification.json", {"status": "passed", "cases": cases,
                                          "binary_sha256": sha(binary)})


if __name__ == "__main__":
    main()
