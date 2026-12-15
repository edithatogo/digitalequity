#!/usr/bin/env python3
"""Qualify the assembled foundation through the actual offline Rust CLI.

Supply positive, retained output directories from the final native qualification
suites. This is a development check, not a source importer or analytical engine.

Example:
  python tests/qualify_foundation.py --binary target/release/dhe \
    --runtime runtime.local.json --output /absolute/new/foundation-check \
    --dependency /absolute/pr3-5/population-allocation \
    --dependency /absolute/pr3-5/gcp-covariates \
    --dependency /absolute/pr3-5/seifa-covariates \
    --dependency /absolute/pr3-5/mmm-classification \
    --dependency /absolute/pr6-8/coverage \
    --dependency /absolute/pr6-8/radio \
    --dependency /absolute/pr6-8/interventions \
    --dependency /absolute/pr9/baseline.output
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DATA_CONTRACTS = frozenset({
    "area", "area_crosswalk", "population", "covariate", "classification",
    "coverage_domain", "coverage_prediction", "radio_site", "radio_transmitter",
    "intervention", "road_edge", "route_time", "facility",
})
PROVENANCE_CONTRACTS = frozenset({"source_release", "run_manifest"})


def sha(path):
    hasher = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def key(row, fields):
    return json.dumps([row[field] for field in fields], separators=(",", ":"), ensure_ascii=False)


def merge_dependencies(dependencies, catalogue):
    """Expected set union only; no data transformations or provenance rewriting."""
    expected = {}
    refs = []
    for directory in dependencies:
        assert directory.is_dir(), f"dependency must be an output directory: {directory}"
        assert (directory / "manifest.json").is_file(), f"dependency has no producing manifest: {directory}"
        bundle_path = directory / "bundle.json"
        bundle = read(bundle_path)
        assert bundle["bundle_kind"] == "canonical", f"dependency is not canonical: {directory}"
        refs.append({"path": str(bundle_path), "sha256": sha(bundle_path)})
        for name, table in bundle["tables"].items():
            fields = catalogue[name]["primary_key"]
            target = expected.setdefault(name, {})
            local_keys = set()
            for row in table["rows"]:
                identity = key(row, fields)
                assert identity not in local_keys, f"duplicate dependency primary key: {name} {identity}"
                local_keys.add(identity)
                if identity in target:
                    assert target[identity] == row, f"conflicting dependency rows: {name} {identity}"
                else:
                    target[identity] = row
    missing = sorted(name for name in DATA_CONTRACTS if not expected.get(name))
    assert not missing, f"complete foundation needs nonempty data contracts: {missing}"
    assert expected.get("source_release") and expected.get("run_manifest"), "source/run provenance is absent"
    return expected, sorted(refs, key=lambda ref: ref["sha256"])


def native_projection(runtime, parquet, fields):
    quote_id = lambda text: '"' + text.replace('"', '""') + '"'
    quote_text = lambda text: "'" + str(text).replace("'", "''") + "'"
    sql = "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET threads=1; "
    sql += "SELECT " + ",".join(map(quote_id, fields))
    sql += f" FROM read_parquet({quote_text(parquet)});"
    result = subprocess.run(
        [runtime["tools"]["duckdb"]["path"], "-no-init", "-json"], input=sql,
        text=True, capture_output=True, cwd=ROOT,
        env=dict(os.environ, PROJ_NETWORK="OFF", TZ="UTC"),
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout) if result.stdout.strip() else []


def known_numeric_checks(tables):
    """Check fixed synthetic anchors when the supplied closure includes them."""
    findings = []
    for row in tables["population"]["rows"]:
        if (row["area_type"], row["area_code"], row["geography_version"], row["population_concept"]) == (
            "MB", "00123", "ASGS2021", "usual_resident_persons"
        ):
            assert row["source_count"] == 100 and row["source_count_status"] == "observed"
            findings.append({"check": "synthetic_source_population", "value": 100})
        if row["population_concept"] == "usual_resident_persons_area_allocated" and row["geography_version"] == "ASGS2026" and row["area_code"] in {"A", "B"}:
            expected = {"A": 25.0, "B": 75.0}[row["area_code"]]
            assert abs(row["population_estimate"] - expected) <= 1e-6
            findings.append({"check": "synthetic_allocated_population", "area_code": row["area_code"], "value": row["population_estimate"]})
    for row in tables["covariate"]["rows"]:
        if row["area_type"] == "SA2" and row["area_code"] == "00123" and row["variable_id"] == "age_65_plus_share":
            assert row["numerator"] == 80 and row["denominator"] == 100
            assert abs(row["value"] - 0.8) <= 1e-12
            findings.append({"check": "synthetic_80_of_100", "value": row["value"]})
    for row in tables["route_time"]["rows"]:
        if row["origin_id"] == "main_origin" and row["facility_id"] == "ROUTING-MAIN" and row["scenario_id"] in {"baseline", "closed_way_102"}:
            expected = {"baseline": 1200.0, "closed_way_102": 2400.0}[row["scenario_id"]]
            assert row["route_status"] == "reachable" and abs(row["duration_s"] - expected) <= 0.1
            findings.append({"check": "synthetic_native_route", "scenario": row["scenario_id"], "duration_s": row["duration_s"]})
        if row["origin_id"] == "island_origin" and row["facility_id"] == "ROUTING-MAIN":
            assert row["route_status"] == "unreachable" and row["duration_s"] is None
            findings.append({"check": "synthetic_disconnected_island", "duration_s": None})
    return findings


def main(args):
    dependencies = [path.resolve() for path in args.dependency]
    assert len(set(dependencies)) == len(dependencies), "duplicate dependency directory"
    output = args.output.resolve()
    assert not output.exists(), "qualification output must be a new directory"
    assert not any(output.is_relative_to(path) for path in dependencies), "qualification must not modify a dependency output directory"
    catalogue = read(ROOT / "contracts/0.1.0/catalogue.json")["tables"]
    expected, refs = merge_dependencies(dependencies, catalogue)
    output.mkdir(parents=True)
    executable = output / "qualified-dhe"
    shutil.copy2(args.binary.resolve(), executable)
    runtime_path = args.runtime.resolve()
    runtime_hash = sha(runtime_path)
    runtime = read(runtime_path)
    duckdb_path = Path(runtime["tools"]["duckdb"]["path"])
    if not duckdb_path.is_absolute():
        runtime["tools"]["duckdb"]["path"] = str((runtime_path.parent / duckdb_path).resolve())
    job = {"operation": "assemble-foundation", "assets": [], "parameters": {}, "dependencies": refs}
    job_path = output / "job.json"
    save(job_path, job)
    assembled = output / "foundation"

    def call(name, command):
        result = subprocess.run(
            [str(executable), "--runtime", str(runtime_path), "--offline", *command],
            cwd=ROOT, text=True, capture_output=True,
        )
        (output / f"{name}.stdout.json").write_text(result.stdout)
        (output / f"{name}.stderr.txt").write_text(result.stderr)
        assert result.returncode == 0, (name, result.stderr)
        value = json.loads(result.stdout)
        assert value["status"] == "passed", value
        return value

    assembly_report = call("assembly", ["run", "--job", str(job_path), "--output", str(assembled)])
    call("manifest-verification", ["manifest", "verify", "--input", str(assembled / "manifest.json")])
    bundle = read(assembled / "bundle.json")
    manifest = read(assembled / "manifest.json")
    tables = bundle["tables"]
    assert manifest["network_mode"] == "offline"
    assert manifest["parameters"]["executable_sha256"] == sha(executable)
    assert "seccomp" in manifest["parameters"]["offline_enforcement"]
    assert sorted(manifest["parameters"]["dependency_bundle_sha256"]) == sorted(ref["sha256"] for ref in refs)
    assert set(tables) == set(expected), "assembly added or dropped a table"
    data_tables = set(expected) - PROVENANCE_CONTRACTS
    assert DATA_CONTRACTS <= data_tables and len(DATA_CONTRACTS) == 13
    produced = {item["table"]: item for item in manifest["outputs"]}
    assert len(produced) == len(manifest["outputs"]) and set(produced) == data_tables
    summary = {}
    for name in sorted(expected):
        pk = catalogue[name]["primary_key"]
        actual = {key(row, pk): row for row in tables[name]["rows"]}
        assert len(actual) == len(tables[name]["rows"]), f"duplicate assembled primary key: {name}"
        if name == "run_manifest":
            for identity, row in expected[name].items():
                assert actual.get(identity) == row, "ancestor run provenance changed"
            new_runs = set(actual) - set(expected[name])
            assert new_runs == {key(manifest, pk)}, "assembly must add exactly its producing manifest"
            continue
        assert actual == expected[name], f"assembly changed dependency rows or their provenance: {name}"
        if name in PROVENANCE_CONTRACTS:
            continue
        item = produced[name]
        path = assembled / item["path"]
        assert path.parent == assembled and path.suffix == ".parquet"
        with path.open("rb") as parquet:
            assert parquet.read(4) == b"PAR1"
            parquet.seek(-4, 2)
            assert parquet.read(4) == b"PAR1"
        assert sha(path) == item["sha256"]
        # Read the physical files independently. Every full PK and original
        # source/run reference must survive, not merely the JSON row counts.
        projection = list(dict.fromkeys([*pk, "source_release_id", "run_id"]))
        physical = native_projection(runtime, path, projection)
        physical_keys = {key(row, pk): row for row in physical}
        expected_projection = {identity: {field: row[field] for field in projection} for identity, row in expected[name].items()}
        assert len(physical_keys) == len(physical) and physical_keys == expected_projection, f"physical keys/provenance differ: {name}"
        summary[name] = {"rows": len(actual), "sha256": item["sha256"], "content_sha256": item["content_sha256"], "original_row_provenance": "preserved"}
    assert sha(runtime_path) == runtime_hash, "runtime configuration changed during qualification"
    result = {
        "status": "passed", "scope": "local foundation dependency assembly; no new analytical estimator",
        "required_data_contract_count": 13, "required_data_contracts": sorted(DATA_CONTRACTS),
        "future_interfaces_not_required": ["workforce_area", "service_use_area"],
        "dependency_count": len(refs), "dependencies": refs, "tables": summary,
        "known_numeric_checks": known_numeric_checks(tables),
        "source_release_count": len(tables["source_release"]["rows"]),
        "preserved_ancestor_run_count": len(expected["run_manifest"]),
        "assembly_run_id": manifest["run_id"], "bundle_sha256": sha(assembled / "bundle.json"),
        "binary_sha256": sha(executable), "runtime_sha256": runtime_hash,
        "offline_manifest_verification": "passed", "assembly_report": assembly_report,
    }
    save(output / "qualification.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=ROOT / "target/release/dhe")
    parser.add_argument("--runtime", type=Path, default=ROOT / "runtime.local.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dependency", type=Path, action="append", required=True)
    main(parser.parse_args())
