#!/usr/bin/env python3
"""Development acceptance for bounded coverage, RRL and MBSP native imports.

Runs the Rust CLI; never acquires source data or implements spatial analytics.
Optional --real-jobs uses separately acquired, rights-admitted local examples.
"""
from __future__ import annotations
import argparse
import copy
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures/foundation"


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def near(actual, expected, tolerance=1e-8):
    assert abs(actual - expected) <= tolerance, (actual, expected, tolerance)


class Qualification:
    def __init__(self, binary, runtime, output):
        built_binary = binary.resolve()
        self.runtime = runtime.resolve()
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        (self.output / "jobs").mkdir()
        # Other slice workers may rebuild target/debug/dhe while this suite is
        # executing. Preserve the exact executable being qualified so its
        # manifest hash remains readable and no later build changes this run.
        self.binary = self.output / "dhe-under-test"
        shutil.copy2(built_binary, self.binary)
        self.cases = []

    def record(self, name, detail):
        item = {"case": name, "status": "passed", "detail": detail}
        self.cases.append(item)
        print(json.dumps(item), flush=True)

    def template(self, family, filename="job.json"):
        return self.load_job(FIXTURES / family / filename)

    def load_job(self, path):
        value = read(path)
        for asset in value["assets"]:
            for field in ("path", "terms_path"):
                if asset.get(field):
                    asset[field] = str((path.parent / asset[field]).resolve())
        return value

    def run(self, name, job, error=None):
        path = self.output / "jobs" / f"{name}.json"
        save(path, job)
        output = self.output / name
        cmd = [str(self.binary), "--runtime", str(self.runtime), "--offline", "run", "--job", str(path), "--output", str(output)]
        result = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
        if error is not None:
            assert result.returncode != 0, f"{name}: invalid job unexpectedly passed"
            assert error in result.stderr, (name, error, result.stderr)
            assert not output.exists(), f"{name}: failure published a partial output"
            self.record(name, {"rejected": error, "partial_output": False})
            return None
        assert result.returncode == 0, (name, result.stderr)
        report = json.loads(result.stdout)
        assert report["status"] == "passed"
        return output, report["diagnostics"]

    def rows(self, output, table):
        return read(output / "bundle.json")["tables"][table]["rows"]

    def mutate(self, name, job, role, edit, kind="json"):
        job = copy.deepcopy(job)
        asset = next(a for a in job["assets"] if a["role"] == role)
        old = Path(asset["path"])
        path = self.output / "jobs" / f"{name}-asset{old.suffix}"
        if kind == "json":
            value = read(old)
            edit(value)
            save(path, value)
        else:
            reader = csv.DictReader(io.StringIO(old.read_text()))
            rows = list(reader)
            fields = list(reader.fieldnames)
            edit(rows, fields)
            with path.open("w", newline="") as target:
                writer = csv.DictWriter(target, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
        asset["path"] = str(path)
        asset["receipt"]["sha256"] = sha(path)
        return job

    def verify_manifest(self, name, output):
        command = [str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify", "--input", str(output / "manifest.json")]
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        assert result.returncode == 0, result.stderr
        manifest = read(output / "manifest.json")
        assert manifest["crs_operations"], "actual transforms must not have an empty receipt"
        for item in manifest["outputs"]:
            path = output / item["path"]
            data = path.read_bytes()
            assert data[:4] == b"PAR1" and data[-4:] == b"PAR1"
            assert sha(path) == item["sha256"]
        self.record(name, {"physical_parquet_and_manifest": "verified", "crs_operations": manifest["crs_operations"]})

    def synthetic(self):
        coverage_job = self.template("coverage")
        coverage, diagnostic = self.run("coverage", coverage_job)
        rows = self.rows(coverage, "coverage_prediction")
        assert len(rows) == 5 and diagnostic["source_prediction_count"] == 6
        areas = {r["standard_tier"]: r["area_m2"] for r in diagnostic["exclusive_tier_areas"] if r["footprint_id"] == "WHOLESALE-1"}
        near(areas["good"], 250000.0, 1.0)
        near(areas["moderate"], 750000.0, 1.0)
        near(sum(areas.values()), 1000000.0, 1.0)
        assert diagnostic["brands_by_host"]["HOST-A"] == ["MVNO-1", "MVNO-2"]
        assert diagnostic["distinct_host_count"] == 3
        assert diagnostic["physical_independence_established"] is False
        assert diagnostic["triple_zero_reachability"] == "not_established"
        legacy = next(r for r in rows if r["coverage_regime"] == "carrier_legacy")
        assert legacy["standard_tier"] is None and legacy["map_reference_date"] == "2026-01-31"
        assert legacy["publication_date"] == "2026-09-22"
        domains = self.rows(coverage, "coverage_domain")
        assert sum(d["is_exhaustive"] is None for d in domains) == 1
        assert sum(d["is_exhaustive"] is False for d in domains) == 2
        self.record("coverage_partition_and_network_semantics", {"areas_m2": areas, "duplicate_removed": 1, "brands_on_HOST_A": 2, "hosts": 3, "independent_failures_claimed": False})
        four, detail = self.run("four-standard-tiers", self.template("coverage", "job-four-tiers.json"))
        assert len(self.rows(four, "coverage_prediction")) == 4
        assert {r["standard_tier"] for r in detail["exclusive_tier_areas"]} == {"good", "moderate", "basic", "no_coverage"}
        for area in detail["exclusive_tier_areas"]:
            near(area["area_m2"], 250000.0, 1.0)
        self.record("four_tiers_are_exclusive", detail["exclusive_tier_areas"])
        def only_unknown_domain(data):
            data["features"] = [f for f in data["features"] if f["properties"]["record_type"] == "coverage_domain" and f["properties"]["is_exhaustive"] is None]
        job = self.mutate("unknown-domain", coverage_job, "coverage", only_unknown_domain)
        unknown, detail = self.run("domain-with-no-prediction", job)
        assert self.rows(unknown, "coverage_prediction") == []
        assert self.rows(unknown, "coverage_domain")[0]["is_exhaustive"] is None
        assert detail["absence_without_exhaustive_domain"] == "unknown"
        self.record("absence_is_unknown", {"prediction_rows": 0, "is_exhaustive": None, "no_coverage_rows_invented": 0})
        def legacy_tier(data):
            next(f for f in data["features"] if f["properties"].get("coverage_regime") == "carrier_legacy")["properties"]["standard_tier"] = "good"
        self.run("legacy-tier-rejected", self.mutate("legacy-tier", coverage_job, "coverage", legacy_tier), "legacy/unknown coverage cannot carry a standard tier")
        def native_crs(data):
            data["crs"]["properties"]["name"] = "urn:ogc:def:crs:EPSG::4326"
        self.run("native-crs-mismatch-rejected", self.mutate("native-crs", coverage_job, "coverage", native_crs), "native source CRS disagrees")
        def coordinates_z(points):
            if isinstance(points[0], (int, float)):
                return points + [5.0]
            return [coordinates_z(p) for p in points]
        def polygon_z(data):
            data["features"][0]["geometry"]["coordinates"] = coordinates_z(data["features"][0]["geometry"]["coordinates"])
        self.run("coverage-z-rejected", self.mutate("coverage-z", coverage_job, "coverage", polygon_z), "not 2D")
        def invalid_ring(data):
            data["features"][0]["geometry"]["coordinates"] = [[[[145, -17], [146, -16], [145, -16], [146, -17], [145, -17]]]]
        self.run("coverage-invalid-ring-rejected", self.mutate("invalid-ring", coverage_job, "coverage", invalid_ring), "source coverage is null, invalid")
        job = self.mutate("missing-grid", coverage_job, "coverage", native_crs)
        job["assets"][0]["receipt"]["source_crs"] = "EPSG:4326"
        job["parameters"].update(source_crs="EPSG:4326", operation_ballpark=False, operation_accuracy_m=3.0, coordinate_operation="+proj=hgridshift +grids=missing.tif", operation_evidence="urn:dhe:synthetic:missing-grid")
        self.run("unqualified-grid-rejected", job, "other pipelines/grids are not qualified")
        radio_job = self.template("radio")
        radio, detail = self.run("radio", radio_job)
        sites = self.rows(radio, "radio_site")
        transmitters = self.rows(radio, "radio_transmitter")
        assert len(sites) == 1 and len(transmitters) == 2 and detail["excluded_receivers"] == 1
        assert sites[0]["source_site_id"] == "00123" and sites[0]["position_accuracy_m"] is None
        tx = next(t for t in transmitters if ":spectrum:" in t["transmitter_id"])
        near(tx["eirp_dbm"], 40.0); near(tx["downtilt_deg"], 4.0)
        apparatus = next(t for t in transmitters if ":apparatus:" in t["transmitter_id"])
        assert apparatus["eirp_dbm"] is None and apparatus["parameter_status"]["eirp_dbm"] == "unknown"
        assert apparatus["downtilt_deg"] is None and apparatus["azimuth_deg"] == 0
        assert detail["independent_live_cells_established"] is False and detail["client_fields_ingested"] is False
        self.record("technical_radio_inventory", {"site_code": "00123", "transmitters": 2, "excluded_receivers": 1, "10W_dbm": 40, "unknown_power": None, "source_negative_tilt_to_downtilt": 4})
        unqualified = copy.deepcopy(radio_job)
        del unqualified["parameters"]["bandwidth_unit"]
        del unqualified["parameters"]["bandwidth_unit_evidence"]
        out, detail = self.run("radio-bandwidth-unknown", unqualified)
        assert all(t["bandwidth_hz"] is None for t in self.rows(out, "radio_transmitter"))
        assert detail["unqualified_bandwidth_count"] == 2
        self.record("bandwidth_unit_not_invented", {"unknown": 2})
        def client_field(rows, fields):
            fields.append("CLIENT_NAME")
            for row in rows:
                row["CLIENT_NAME"] = "Synthetic prohibited field"
        self.run("client-field-rejected", self.mutate("client", radio_job, "sites", client_field, "csv"), "unreviewed/prohibited RRL column")
        def zero_watts(rows, fields):
            rows[0]["EIRP"] = "0"
        self.run("zero-watts-rejected", self.mutate("zero-watts", radio_job, "devices", zero_watts, "csv"), "EIRP watts must be positive")
        def unmatched_licence(rows, fields):
            rows[0]["LICENCE_NO"] = "absent"
        self.run("unmatched-radio-licence-rejected", self.mutate("missing-licence", radio_job, "devices", unmatched_licence, "csv"), "unmatched RRL licence")
        intervention_job = self.template("interventions")
        interventions, detail = self.run("interventions", intervention_job)
        values = {r["funded_site_id"]: r for r in self.rows(interventions, "intervention")}
        assert len(values) == 4
        assert values["SYN-01"]["award_date"] == "2020-01-02" and values["SYN-01"]["service_start_date"] is None
        assert values["SYN-01"]["geometry"] is None
        assert values["SYN-02"]["construction_date"] == "2021-04-16" and values["SYN-02"]["service_start_date"] is None
        assert values["SYN-03"]["service_start_date"] is None
        interval = next(i for i in values["SYN-03"]["date_intervals"] if i["event"] == "service_start")
        assert interval["start"] == "2022-11-01" and interval["end"] == "2022-12-01"
        assert values["SYN-04"]["service_start_date"] == "2022-06-15"
        assert (detail["exact_service_start_count"], detail["interval_service_start_count"], detail["unknown_service_start_count"]) == (1, 1, 2)
        assert detail["completion_dates_promoted_to_activation"] == 0
        self.record("funding_and_activation_are_separate", {"exact_service": 1, "interval_service": 1, "unknown_service": 2, "month_interval": interval, "completion_promoted": 0})
        def duplicate_event(rows, fields):
            rows.append(copy.deepcopy(rows[0]))
        self.run("conflicting-event-rejected", self.mutate("duplicate-event", intervention_job, "event_evidence", duplicate_event, "csv"), "duplicate/conflicting intervention event evidence")
        def absent_site(rows, fields):
            rows[0]["funded_site_id"] = "absent"
        self.run("unmatched-event-site-rejected", self.mutate("absent-site", intervention_job, "event_evidence", absent_site, "csv"), "event evidence references an absent funded site")
        def point_z(data):
            next(f for f in data["features"] if f["geometry"] is not None)["geometry"]["coordinates"].append(10.0)
        self.run("intervention-z-rejected", self.mutate("point-z", intervention_job, "interventions", point_z), "valid 2D point or explicit null")
        self.verify_manifest("coverage_physical_receipt", coverage)
        self.verify_manifest("radio_physical_receipt", radio)
        self.verify_manifest("intervention_physical_receipt", interventions)

    def real(self, directory):
        coverage, detail = self.run("real-accc", self.load_job(directory / "job-real-coverage.json"))
        rows = self.rows(coverage, "coverage_prediction")
        assert len(rows) == 1 and rows[0]["coverage_regime"] == "carrier_legacy" and rows[0]["standard_tier"] is None
        assert self.rows(coverage, "coverage_domain")[0]["is_exhaustive"] is False
        self.record("real_accc_bounded_positive_polygon", {"features": 1, "regime": "carrier_legacy", "domain_exhaustive": False})
        radio, detail = self.run("real-rrl", self.load_job(directory / "job-real-radio.json"))
        sites = self.rows(radio, "radio_site"); txs = self.rows(radio, "radio_transmitter")
        assert len(sites) == 1 and len(txs) == 2 and sites[0]["source_site_id"] == "400807"
        endian, kind, x, y = struct.unpack("<BIdd", bytes.fromhex(sites[0]["geometry"]))
        assert endian == 1 and kind == 1
        near(x, 153.04110502977048, 1e-10); near(y, -27.49137844673896, 1e-10)
        assert sites[0]["position_accuracy_m"] == 10.0
        for tx in txs:
            near(tx["eirp_dbm"], 10.0 * math.log10(3715.0) + 30.0, 1e-10)
            assert tx["bandwidth_hz"] is None and tx["parameter_status"]["bandwidth_hz"] == "unknown"
        self.record("real_rrl_gda94_control", {"transmitters": 2, "gda2020_xy": [x, y], "source_accuracy_m": 10, "bandwidth_unknown": 2, "no_client_data": True})
        mbsp, detail = self.run("real-mbsp", self.load_job(directory / "job-real-interventions.json"))
        rows = self.rows(mbsp, "intervention")
        assert len(rows) == 5 and detail["unknown_service_start_count"] == 5
        assert all(r["service_start_date"] is None and r["commissioned_date"] is None and r["date_intervals"] == [] for r in rows)
        assert all(r["position_accuracy_m"] is None for r in rows)
        first = next(r for r in rows if r["funded_site_id"] == "MBSP-QLD-001")
        endian, kind, x, y = struct.unpack("<BIdd", bytes.fromhex(first["geometry"]))
        near(x, 145.88665, 1e-10); near(y, -18.4754, 1e-10)
        self.record("real_mbsp_completion_is_not_activation", {"funded_locations": 5, "unknown_service_start": 5, "wgs84_ensemble_operation_accuracy_m": 3.0})
        for name, output in (("real_accc_receipt", coverage), ("real_rrl_receipt", radio), ("real_mbsp_receipt", mbsp)):
            self.verify_manifest(name, output)

    def finish(self):
        save(self.output / "qualification.json", {"status": "passed", "scope": "native PR6–8 bounded import qualification", "binary_sha256": sha(self.binary), "runtime_sha256": sha(self.runtime), "cases": self.cases})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=ROOT / "target/debug/dhe")
    parser.add_argument("--runtime", type=Path, default=ROOT / "runtime.local.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--real-jobs", type=Path)
    args = parser.parse_args()
    qualification = Qualification(args.binary, args.runtime, args.output)
    qualification.synthetic()
    if args.real_jobs:
        qualification.real(args.real_jobs.resolve())
    qualification.finish()
