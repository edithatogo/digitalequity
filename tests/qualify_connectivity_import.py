#!/usr/bin/env python3
"""Native acceptance for the bounded local Ookla adapter; no acquisition.

Python only drives the Rust CLI and prepares synthetic source mutations with
native DuckDB. It does not implement the production import or spatial analysis.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures/connectivity-import"
COLUMNS = {
    "quadkey": "VARCHAR", "tile": "VARCHAR", "tile_x": "DOUBLE", "tile_y": "DOUBLE",
    "avg_d_kbps": "BIGINT", "avg_u_kbps": "BIGINT", "avg_lat_ms": "BIGINT",
    "avg_lat_down_ms": "INTEGER", "avg_lat_up_ms": "INTEGER", "tests": "BIGINT", "devices": "BIGINT",
}


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


class Qualification:
    def __init__(self, binary, runtime, output):
        self.runtime = runtime.resolve()
        self.config = read(self.runtime)
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        (self.output / "jobs").mkdir()
        (self.output / "failed-candidates").mkdir()
        self.binary = self.output / "dhe-under-test"
        shutil.copy2(binary.resolve(), self.binary)
        self.cases = []

    def native(self, sql):
        prefix = (
            "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; "
            "SET threads=1; LOAD " + literal(self.config["spatial"]["path"]) + "; "
        )
        result = subprocess.run(
            [self.config["tools"]["duckdb"]["path"], "-no-init", ":memory:", "-json", "-c", prefix + sql],
            text=True, capture_output=True, cwd=ROOT,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout or "[]")

    def record(self, name, detail):
        item = {"case": name, "status": "passed", "detail": detail}
        self.cases.append(item)
        print(json.dumps(item), flush=True)

    def job(self):
        job = read(FIXTURES / "job.json")
        for asset in job["assets"]:
            for field in ("path", "terms_path"):
                asset[field] = str((FIXTURES / asset[field]).resolve())
        for dependency in job["dependencies"]:
            dependency["path"] = str((FIXTURES / dependency["path"]).resolve())
        return job

    def run(self, name, job, error=None):
        path = self.output / "jobs" / (name + ".json")
        save(path, job)
        out = self.output / name
        command = [str(self.binary), "--runtime", str(self.runtime), "--offline", "run", "--job", str(path), "--output", str(out)]
        result = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
        (self.output / "jobs" / (name + ".stdout")).write_text(result.stdout)
        (self.output / "jobs" / (name + ".stderr")).write_text(result.stderr)
        if error is not None:
            assert result.returncode != 0, name + ": invalid candidate unexpectedly accepted"
            assert error in result.stderr, (name, error, result.stderr)
            assert not out.exists(), name + ": failed candidate published an output"
            receipt = {
                "status": "rejected", "candidate": name, "job_sha256": sha(path),
                "exit_status": result.returncode, "expected_reason": error,
                "stderr": result.stderr, "published_output": False,
                "receipt_scope": "Qualification driver captured CLI rejection; outside accepted immutable outputs",
            }
            save(self.output / "failed-candidates" / (name + ".json"), receipt)
            self.record(name, {"rejected": error, "partial_output": False})
            return None
        assert result.returncode == 0, (name, result.stderr)
        report = json.loads(result.stdout)
        assert report["status"] == "passed", report
        return out, report["diagnostics"]

    def mutate_source(self, name, edit, columns=None, keep_duplicates=False):
        rows = read(FIXTURES / "source-rows.json")
        if not keep_duplicates:
            rows = rows[:3]
        edit(rows)
        rows_path = self.output / "jobs" / (name + "-source.json")
        save(rows_path, rows)
        parquet = rows_path.with_suffix(".parquet")
        cols = columns or COLUMNS
        declared = "{" + ",".join(literal(k) + ":" + literal(v) for k, v in cols.items()) + "}"
        self.native(
            "COPY (SELECT * FROM read_json(" + literal(rows_path) + ",format='array',columns=" + declared + ")) "
            "TO " + literal(parquet) + " (FORMAT PARQUET,COMPRESSION ZSTD);"
        )
        job = self.job()
        job["assets"][0]["path"] = str(parquet)
        job["assets"][0]["receipt"]["sha256"] = sha(parquet)
        return job

    def rows(self, output):
        return read(output / "bundle.json")["tables"]["connectivity_observation"]["rows"]

    def verify(self, output):
        result = subprocess.run(
            [str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify", "--input", str(output / "manifest.json")],
            capture_output=True, text=True, cwd=ROOT,
        )
        assert result.returncode == 0, result.stderr
        manifest = read(output / "manifest.json")
        artifact = next(o for o in manifest["outputs"] if o["table"] == "connectivity_observation")
        p = output / artifact["path"]
        with p.open("rb") as f:
            assert f.read(4) == b"PAR1"
            f.seek(-4, 2)
            assert f.read() == b"PAR1"
        assert sha(p) == artifact["sha256"]
        physical = self.native("SELECT type FROM parquet_schema(" + literal(p) + ") WHERE name='geometry';")
        assert physical == [{"type": "BYTE_ARRAY"}], physical
        geo = self.native("SELECT decode(value) v FROM parquet_kv_metadata(" + literal(p) + ") WHERE decode(key)='geo';")
        assert len(geo) == 1
        metadata = json.loads(geo[0]["v"])
        assert metadata["columns"]["geometry"]["crs"]["id"] == {"authority": "EPSG", "code": 7844}
        assert any(o["accuracy_m"] == 3.0 and "8450" in o["operation_id"] for o in manifest["crs_operations"])
        return manifest

    def synthetic(self):
        accepted, diagnostic = self.run("accepted-synthetic", self.job())
        rows = self.rows(accepted)
        assert len(rows) == 3
        assert diagnostic["selected_record_count"] == 4 and diagnostic["duplicate_rejected_count"] == 1
        assert len({(r["source_release_id"], r["source_record_id"], r["metric_support_id"]) for r in rows}) == 3
        self.record("three_unique_and_one_duplicate", {"normalized": 3, "duplicate_rejected": 1})
        assert [r["upload_mbps"] for r in rows] == [5.0, 4.999, 5.001]
        assert rows[2]["download_mbps"] == 0.0 and rows[2]["download_status"] == "observed"
        assert all(r["source_upload_metric"] == "avg_u_kbps" and r["source_upload_unit"] == "kbps" for r in rows)
        self.record("decimal_kbps_conversion_and_observed_zero", {"upload_mbps": [r["upload_mbps"] for r in rows], "zero_status": rows[2]["download_status"]})
        assert [r["source_latency_ms"] for r in rows] == [100.0, 101.0, None]
        assert rows[2]["source_latency_status"] == "unknown"
        assert all(r["rtt_ms"] is None and r["rtt_status"] == "unknown" and r["source_rtt_metric"] is None for r in rows)
        assert rows[0]["loaded_download_latency_ms"] == 800.0 and rows[0]["loaded_upload_latency_ms"] == 900.0
        assert rows[1]["loaded_download_latency_ms"] is None and rows[1]["loaded_download_latency_status"] == "unknown"
        assert rows[2]["source_latency_ms"] is None and rows[2]["loaded_download_latency_ms"] == 90.0
        self.record("source_latency_rtt_and_loaded_metrics_remain_distinct", {"source_latency_ms": [100, 101, None], "certified_rtt": "unknown", "loaded_not_substituted": True})
        assert all(r["observed_start"] == "2025-01-01T00:00:00Z" and r["observed_end"] == "2025-04-01T00:00:00Z" for r in rows)
        assert all(r["captured_at"] is None and r["source_timezone"] is None and r["time_normalization"] == "calendar_interval_utc" for r in rows)
        self.record("half_open_quarter_without_invented_test_times", {"start": "2025-01-01", "end_exclusive": "2025-04-01", "source_timezone": None})
        q4_job = self.job()
        q4_job["parameters"]["quarter"] = 4
        q4_job["assets"][0]["receipt"].update({"observed_start": "2025-10-01T00:00:00Z", "observed_end": "2026-01-01T00:00:00Z", "reference_period": "2025Q4"})
        q4, _ = self.run("quarter-four-boundary", q4_job)
        assert all(r["observed_start"] == "2025-10-01T00:00:00Z" and r["observed_end"] == "2026-01-01T00:00:00Z" for r in self.rows(q4))
        self.record("quarter_four_rolls_to_next_calendar_year", {"start": "2025-10-01", "end_exclusive": "2026-01-01"})
        fields = ["operator_id", "host_network_id", "network_sharing_group", "brand_id", "footprint_id", "technology", "technology_mode"]
        assert all(all(r[f] is None for f in fields) and r["setting"] == "unknown" and r["access_mode"] == "mobile" for r in rows)
        assert all(r["evidence_kind"] == "tile_aggregate" and r["statistic_kind"] == "mean" and r["joint_support"] == "marginal_aggregate" for r in rows)
        self.record("unknown_network_setting_and_marginal_support", {"carrier_assigned": False, "individual_outcomes_invented": False})
        assert [r["n_tests"] for r in rows] == [2, 2, 1] and [r["n_devices"] for r in rows] == [1, 1, 1]
        assert all(r["n_independent_units"] is None and r["n_independent_units_status"] == "unknown" and r["cluster_id"] is None for r in rows)
        assert all(r["native_resolution_m"] is None and r["location_uncertainty_m"] is None for r in rows)
        self.record("counts_do_not_invent_independent_support_or_accuracy", {"tile_tests": [2, 2, 1], "tile_devices": [1, 1, 1], "independent_units": None})
        manifest = self.verify(accepted)
        comparison = self.native(
            "SELECT count(*)::BIGINT n FROM read_parquet(" + literal(accepted / "connectivity_observation.parquet") + ") o "
            "JOIN (SELECT DISTINCT quadkey,tile FROM read_parquet(" + literal(FIXTURES / "source.parquet") + ")) s "
            "ON o.source_record_id=s.quadkey WHERE ST_Equals(o.geometry,ST_Multi(ST_GeomFromText(s.tile)));"
        )
        assert comparison == [{"n": 3}], comparison
        self.record("actual_geoparquet_and_whole_tile_geometry", {"native_geometry_equal": 3, "operation_accuracy_m": 3.0, "source_location_accuracy": None})
        rerun, _ = self.run("identical-rerun", self.job())
        assert read(rerun / "bundle.json")["tables"]["connectivity_observation"] == read(accepted / "bundle.json")["tables"]["connectivity_observation"]
        a = next(o for o in manifest["outputs"] if o["table"] == "connectivity_observation")
        b = next(o for o in read(rerun / "manifest.json")["outputs"] if o["table"] == "connectivity_observation")
        assert a["content_sha256"] == b["content_sha256"] and a["sha256"] == b["sha256"]
        self.record("identical_input_replay_is_deterministic", {"content_sha256": a["content_sha256"], "parquet_sha256": a["sha256"]})
        permuted, _ = self.run("permuted-source", self.mutate_source("permuted", lambda r: r.reverse(), keep_duplicates=True))
        scientific = lambda rs: [{k: v for k, v in r.items() if k != "run_id"} for r in rs]
        assert scientific(self.rows(permuted)) == scientific(rows)
        self.record("source_order_does_not_change_normalized_scientific_rows", {"raw_file_provenance_changes": True, "values_and_support_unchanged": True})

        snapshots = {p.relative_to(accepted).as_posix(): sha(p) for p in accepted.rglob("*") if p.is_file()}
        drift = self.mutate_source("schema-drift", lambda r: None, {**COLUMNS, "avg_u_kbps": "DOUBLE"})
        self.run("schema-drift", drift, "source_schema_drift")
        assert snapshots == {p.relative_to(accepted).as_posix(): sha(p) for p in accepted.rglob("*") if p.is_file()}
        self.record("schema_drift_preserves_accepted_release", {"accepted_artifact_count": len(snapshots), "failed_receipt_separate": True})
        extra = self.mutate_source("extra-field", lambda r: [x.update({"unexpected": "new"}) for x in r], {**COLUMNS, "unexpected": "VARCHAR"})
        self.run("extra-source-column", extra, "source_schema_drift")
        conflict = self.mutate_source("conflict", lambda r: r[-1].update({"avg_u_kbps": 1234}), keep_duplicates=True)
        self.run("conflicting-duplicate", conflict, "conflicting_duplicate_source_record")
        self.run("negative-speed", self.mutate_source("negative", lambda r: r[0].update({"avg_u_kbps": -1})), "negative/noninteger source metric")
        self.run("device-count-invalid", self.mutate_source("devices", lambda r: r[0].update({"devices": 3})), "source devices exceed source tests")
        self.run("invalid-quadkey", self.mutate_source("quadkey", lambda r: r[0].update({"quadkey": "311023110201130X"})), "invalid source tile")
        self.run("null-source-geometry", self.mutate_source("null-geometry", lambda r: r[0].update({"tile": None})), "invalid source tile")
        self.run("point-source-geometry", self.mutate_source("point", lambda r: r[0].update({"tile": "POINT (145 -17)"})), "invalid source tile")
        def three_dimensional(rows):
            wkt = rows[0]["tile"]
            ring = wkt[len("POLYGON (("):-2]
            rows[0]["tile"] = "POLYGON Z ((" + ",".join(p + " 7" for p in ring.split(",")) + "))"
        self.run("three-dimensional-source", self.mutate_source("three-d", three_dimensional), "invalid source tile")
        self.run("centroid-mismatch", self.mutate_source("centroid", lambda r: r[0].update({"tile_x": r[0]["tile_x"] + 0.002})), "invalid source tile")
        self.run("distant-centroid-cannot-hide-tile", self.mutate_source("distant-centroid", lambda r: r[0].update({"tile_x": 0.0})), "invalid source tile")
        missing_centroids, _ = self.run("missing-centroids", self.mutate_source("missing-centroids", lambda r: [x.update({"tile_x": None, "tile_y": None}) for x in r]))
        assert len(self.rows(missing_centroids)) == 3
        self.record("selection_uses_polygons_when_centroids_are_missing", {"normalized_rows": 3, "centroid_substitution": False})
        nulls, _ = self.run("missing-measures", self.mutate_source("missing-measures", lambda r: r[0].update({"avg_u_kbps": None, "avg_lat_ms": None, "tests": None, "devices": None})))
        first = self.rows(nulls)[0]
        assert all(first[f] is None for f in ["upload_mbps", "source_latency_ms", "n_tests", "n_devices"])
        assert all(first[f] == "unknown" for f in ["upload_status", "source_latency_status", "n_tests_status", "n_devices_status"])
        self.record("missing_measures_are_unknown_not_zero", {"upload": None, "source_latency": None, "tests": None, "devices": None})
        zeros, _ = self.run("observed-zero-speed", self.mutate_source("zeros", lambda r: r[0].update({"avg_u_kbps": 0, "avg_lat_ms": 0})))
        assert self.rows(zeros)[0]["upload_mbps"] == 0 and self.rows(zeros)[0]["source_latency_ms"] == 0
        assert self.rows(zeros)[0]["upload_status"] == "observed" and self.rows(zeros)[0]["source_latency_status"] == "observed"
        self.record("observed_zero_is_retained", {"upload_mbps": 0, "source_latency_ms": 0})
        empty_job = self.job()
        empty_job["parameters"]["selection_area"]["area_code"] = "00000"
        empty, empty_receipt = self.run("unobserved-selection", empty_job)
        assert self.rows(empty) == [] and empty_receipt["normalized_record_count"] == 0
        assert "unknown empirical support" in empty_receipt["absence_interpretation"]
        self.verify(empty)
        self.record("unobserved_support_is_unknown_not_zero_coverage", {"observations": 0, "coverage_claim": "unknown"})
        for name, edit, error in [
            ("missing-asset", lambda j: j.update({"assets": []}), "missing asset role observations"),
            ("missing-receipt", lambda j: j["assets"][0].pop("receipt"), "missing field `receipt`"),
            ("raw-hash-mismatch", lambda j: j["assets"][0]["receipt"].update({"sha256": "0" * 64}), "source checksum mismatch"),
            ("terms-hash-mismatch", lambda j: j["assets"][0]["receipt"].update({"terms_sha256": "0" * 64}), "source terms checksum mismatch"),
            ("rights-unavailable", lambda j: j["assets"][0]["receipt"].update({"analysis_eligibility": "conditional", "reuse_status": "conditional"}), "source licence/eligibility"),
            ("wrong-quarter", lambda j: j["parameters"].update({"quarter": 2}), "source quarter differs"),
            ("invalid-quarter", lambda j: j["parameters"].update({"quarter": 5}), "quarter must be"),
            ("wrong-source-crs", lambda j: j["assets"][0]["receipt"].update({"source_crs": "EPSG:7844"}), "Ookla source CRS must be"),
            ("mixed-vintage-selection", lambda j: j["parameters"]["selection_area"].update({"geography_version": "ASGS2026"}), "exactly one admitted canonical area triple"),
            ("bounded-limit", lambda j: j["parameters"].update({"max_rows": 2}), "selected rows exceed max_rows"),
        ]:
            candidate = self.job()
            edit(candidate)
            self.run(name, candidate, error)
        assert snapshots == {p.relative_to(accepted).as_posix(): sha(p) for p in accepted.rglob("*") if p.is_file()}
        self.record("accepted_output_survives_all_failed_candidates", {"unchanged": True})

    def real(self, source_dir, area_bundle):
        source_dir = source_dir.resolve()
        source = read(source_dir / "source-receipt.json")
        job = {
            "operation": "connectivity-import", "assets": [{"role": "observations", "path": str(source_dir / "2025-01-01_performance_mobile_tiles.parquet"), "terms_path": str(source_dir / "terms-snapshot.json"), "receipt": source}],
            "parameters": {"adapter": "ookla_mobile_quarter_v1", "year": 2025, "quarter": 1, "selection_area": {"area_type": "SA2", "area_code": "306011138", "geography_version": "ASGS2021"}, "max_rows": 10000},
            "dependencies": [{"path": str(area_bundle.resolve()), "sha256": sha(area_bundle)}],
        }
        out, receipt = self.run("public-ookla-brinsmead", job)
        rows = self.rows(out)
        assert len(rows) == 11 and receipt["duplicate_rejected_count"] == 0
        assert source["sha256"] == "d4449428743a4a64a96be8b23738cfba4cfa1b3aa54e7cf4491bcdf3c68fccae"
        assert sum(r["n_tests"] for r in rows) == 236
        assert all(r["rtt_ms"] is None and r["host_network_id"] is None and r["n_independent_units"] is None for r in rows)
        # Frozen source example from native inspection, independent of importer.
        first = next(r for r in rows if r["source_record_id"] == "3110231110213322")
        assert first["upload_mbps"] == 3.906 and first["download_mbps"] == 0.095
        assert first["source_latency_ms"] == 40.0 and first["loaded_download_latency_ms"] == 1289.0 and first["loaded_upload_latency_ms"] == 1430.0
        self.verify(out)
        self.record("pinned_public_quarter_and_brinsmead_native_selection", {"tile_records": 11, "source_tile_test_sum": 236, "independent_count": None, "certified_rtt": None, "source_sha256": source["sha256"]})
        # The unchanged public bytes and exact known terms must not acquire
        # broader report rights through a copied or mistyped receipt label.
        for name, field, value, error in [
            ("public-terms-not-cc0", "licence_url", "https://creativecommons.org/publicdomain/zero/1.0/", "pinned Ookla terms require canonical CC BY-NC-SA"),
            ("public-terms-name-not-cc0", "licence_name", "CC0-1.0", "pinned Ookla terms require canonical CC BY-NC-SA"),
            ("public-terms-not-unconditional", "redistribution_status", "permitted", "pinned Ookla terms require conditional redistribution"),
        ]:
            candidate = copy.deepcopy(job)
            candidate["assets"][0]["receipt"][field] = value
            self.run(name, candidate, error)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--real-source-dir", type=Path)
    parser.add_argument("--area-bundle", type=Path)
    args = parser.parse_args()
    assert bool(args.real_source_dir) == bool(args.area_bundle), "real source and qualified area dependency must be supplied together"
    q = Qualification(args.binary, args.runtime, args.output)
    q.synthetic()
    if args.real_source_dir:
        q.real(args.real_source_dir, args.area_bundle)
    summary = {"status": "passed", "checks_passed": len(q.cases), "checks": q.cases, "binary_sha256": sha(q.binary), "runtime_sha256": sha(q.runtime)}
    save(q.output / "qualification.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "checks"}), flush=True)


if __name__ == "__main__":
    main()
