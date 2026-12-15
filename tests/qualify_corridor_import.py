#!/usr/bin/env python3
"""Bounded offline qualification of the source-scoped Queensland crash importer.

The driver creates synthetic native CKAN response shapes, runs the compiled Rust
CLI, and checks independently stated identifiers, months, counts and coordinates.
It does not acquire data or compute crash/corridor risk. An optional public source
directory must contain the separately qualified original response and terms.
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
RESOURCE = "e88943c0-5968-4972-a15f-38e120d72ec0"
FIELDS = """Crash_Ref_Number Crash_Severity Crash_Year Crash_Month
Crash_Day_Of_Week Crash_Hour Crash_Nature Crash_Type Crash_Longitude
Crash_Latitude Crash_Street Crash_Street_Intersecting State_Road_Name Loc_Suburb
Loc_Local_Government_Area Loc_Post_Code Loc_Police_Division Loc_Police_District
Loc_Police_Region Loc_Queensland_Transport_Region Loc_Main_Roads_Region
Loc_ABS_Statistical_Area_2 Loc_ABS_Statistical_Area_3 Loc_ABS_Statistical_Area_4
Loc_ABS_Remoteness Loc_State_Electorate Loc_Federal_Electorate
Crash_Controlling_Authority Crash_Roadway_Feature Crash_Traffic_Control
Crash_Speed_Limit Crash_Road_Surface_Condition Crash_Atmospheric_Condition
Crash_Lighting_Condition Crash_Road_Horiz_Align Crash_Road_Vert_Align
Crash_DCA_Code Crash_DCA_Description Crash_DCA_Group_Description
DCA_Key_Approach_Dir Count_Casualty_Fatality Count_Casualty_Hospitalised
Count_Casualty_MedicallyTreated Count_Casualty_MinorInjury Count_Casualty_Total
Count_Unit_Car Count_Unit_Motorcycle_Moped Count_Unit_Truck Count_Unit_Bus
Count_Unit_Bicycle Count_Unit_Pedestrian Count_Unit_Other""".split()


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def raw_record(key="0007", api_id=1, year=2025, month="February"):
    row = {field: None for field in FIELDS}
    row.update({field: "0" for field in FIELDS if field.startswith("Count_")})
    row.update({
        "_id": api_id, "Crash_Ref_Number": key, "Crash_Severity": "Fatal",
        "Crash_Year": str(year), "Crash_Month": month,
        "Crash_Day_Of_Week": "Monday", "Crash_Hour": "8",
        "Crash_Longitude": "145", "Crash_Latitude": "-17",
        "Loc_Local_Government_Area": "Cairns Region", "Loc_ABS_Statistical_Area_2": "Synthetic named area",
        "Count_Casualty_Fatality": "1", "Count_Casualty_Hospitalised": "2", "Count_Casualty_Total": "3",
    })
    return row


def native_response(year=2025, rows=None, crs="EPSG:7844"):
    if rows is None:
        first = raw_record(year=year)
        second = raw_record("0008", 2, year, "December")
        second.update({"Crash_Severity": "Hospitalisation", "Count_Casualty_Fatality": "0", "Count_Casualty_Hospitalised": "1", "Count_Casualty_Total": "1", "Crash_Longitude": "146", "Crash_Latitude": "-18"})
        third = raw_record("0009", 3, year, "March")
        third.update({"Crash_Severity": "Medical treatment", "Count_Casualty_Fatality": "0", "Count_Casualty_Hospitalised": "0", "Count_Casualty_MedicallyTreated": "1", "Count_Casualty_Total": "1", "Crash_Longitude": None, "Crash_Latitude": None})
        rows = [first, second, third]
    fields = [{"id": "_id", "type": "int"}]
    for field in FIELDS:
        note = "Explicitly synthetic native field; not publisher evidence."
        if field in ("Crash_Longitude", "Crash_Latitude"):
            note = "Synthetic coordinate in " + ("GDA2020" if crs == "EPSG:7844" else str(crs))
        fields.append({"id": field, "type": "text", "info": {"label": field, "notes": note, "type_override": ""}})
    return {"help": "urn:synthetic:qld-crashes:ckan", "success": True, "result": {
        "filters": {"Crash_Year": str(year), "Loc_Local_Government_Area": "Cairns Region"},
        "include_total": True, "limit": 500, "offset": 0, "records_format": "objects",
        "resource_id": RESOURCE, "sort": "_id asc", "total_estimation_threshold": None,
        "records": rows, "fields": fields, "_links": {"start": "urn:synthetic:start", "next": "urn:synthetic:next"},
        "total": len(rows), "total_was_estimated": False,
    }}


def receipt(path, crs):
    digest = sha(path)
    return {
        "schema_version": "0.1.0", "source_release_id": "SYNTHETIC_QTM_CRASHES_" + digest[:16],
        "source_id": "SYNTHETIC_QTM_CRASHES", "publisher": "Explicitly synthetic qualification fixture",
        "landing_url": "urn:synthetic:qld-crashes", "asset_uri": Path(path).resolve().as_uri(),
        "release_label": "Synthetic native schema qualification; not actual crash evidence",
        "retrieved_at": "2026-12-15T00:00:00Z", "published_at": None,
        "observed_start": None, "observed_end": None,
        "reference_period": "Synthetic partial calendar dates", "period_type": "calendar_year", "date_precision": "month",
        "sha256": digest, "source_crs": crs, "native_geography": "Synthetic source LGA names and test points",
        "native_resolution": "Synthetic crash and month support; no accuracy assertion",
        "licence_name": "Synthetic test data", "licence_url": None, "terms_sha256": digest,
        "attribution": "Digital Health Equity synthetic qualification; no real crash claim",
        "receipt_status": "verified_asset", "analysis_eligibility": "eligible",
        "analysis_eligibility_reason": "Synthetic contract and native execution acceptance only",
        "access_status": "synthetic", "reuse_status": "permitted", "redistribution_status": "permitted",
        "evidence_url": "urn:synthetic:qld-crashes", "limitations": "Synthetic fixture only",
    }


class Qualification:
    def __init__(self, binary, runtime, output):
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        for name in ("jobs", "sources", "failed-candidates"):
            (self.output / name).mkdir()
        self.binary = self.output / "dhe-under-test"
        shutil.copy2(binary.resolve(), self.binary)
        self.runtime = runtime.resolve()
        self.config = read(self.runtime)
        self.cases = []

    def native(self, sql):
        prefix = "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET threads=1; LOAD " + literal(self.config["spatial"]["path"]) + "; "
        result = subprocess.run([self.config["tools"]["duckdb"]["path"], "-no-init", "-json", ":memory:", "-c", prefix + sql], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout or "[]")

    def job(self, name, edit=None, year=2025, crs="EPSG:7844", rows=None):
        source = native_response(year, rows, crs)
        if edit:
            edit(source)
        path = self.output / "sources" / (name + ".json")
        save(path, source)
        return {"operation": "corridor-import", "assets": [{"role": "crashes", "path": str(path), "receipt": receipt(path, crs)}], "dependencies": [], "parameters": {"expected_year": year, "expected_lga": "Cairns Region"}}

    def run(self, name, job, error=None):
        path = self.output / "jobs" / (name + ".json")
        save(path, job)
        destination = self.output / name
        command = [str(self.binary), "--runtime", str(self.runtime), "--offline", "run", "--job", str(path), "--output", str(destination)]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        (self.output / "jobs" / (name + ".stdout")).write_text(result.stdout)
        (self.output / "jobs" / (name + ".stderr")).write_text(result.stderr)
        if error:
            assert result.returncode != 0, name + ": invalid input accepted"
            assert error in result.stderr, (name, error, result.stderr)
            assert not destination.exists(), name + ": rejected candidate published output"
            save(self.output / "failed-candidates" / (name + ".json"), {"status": "rejected", "job_sha256": sha(path), "expected_reason": error, "stderr": result.stderr, "published_output": False})
            self.record(name, {"rejected": error})
            return None
        assert result.returncode == 0, (name, result.stderr)
        report = json.loads(result.stdout)
        assert report["status"] == "passed", report
        return destination, report["diagnostics"]

    def record(self, name, detail):
        value = {"case": name, "status": "passed", "detail": detail}
        self.cases.append(value)
        print(json.dumps(value), flush=True)

    @staticmethod
    def rows(output):
        return read(output / "bundle.json")["tables"]["crash_event"]["rows"]

    def verify(self, output):
        result = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify", "--input", str(output / "manifest.json")], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        manifest = read(output / "manifest.json")
        assert any(a["path"] == "admission.json" for a in manifest["parameters"]["artifact_files"])
        assert len(manifest["inputs"]) == 1
        return manifest

    def synthetic(self):
        base = self.job("base")
        accepted, diag = self.run("accepted", base)
        rows = self.rows(accepted)
        assert [r["source_crash_id"] for r in rows] == ["0007", "0008"], rows
        assert diag["source_record_count"] == 3 and diag["canonical_record_count"] == 2 and diag["nonspatial_record_count"] == 1
        admission = read(accepted / "admission.json")
        assert len(admission["records"]) == 3
        original = read(base["assets"][0]["path"])["result"]["records"]
        assert [r["raw_record"] for r in admission["records"]] == original
        assert all(set(r["raw_record"]) == set(FIELDS + ["_id"]) for r in admission["records"])
        assert admission["records"][2]["admitted"] is False and admission["records"][2]["location_status"] == "missing_coordinates"
        assert admission["records"][2]["canonical_evidence"]["geometry"] is None
        self.record("two_locations_one_raw_missing_record_and_52_fields_retained", {"source_records": 3, "canonical_records": 2, "nonspatial_records": 1, "native_text_fields": 52})
        assert rows[0]["source_crash_id"] == "0007" and rows[0]["fatalities"] == 1 and rows[0]["hospitalised_casualties"] == 2 and rows[0]["total_casualties"] == 3
        assert rows[1]["fatalities"] == 0 and rows[1]["fatalities_status"] == "observed"
        self.record("opaque_zero_prefixed_ids_and_exact_counts", {"source_crash_id": "0007", "fatalities": 1, "hospitalised": 2, "total": 3, "observed_zero": True})
        assert rows[0]["observed_start"] == "2025-02-01T00:00:00Z" and rows[0]["observed_end"] == "2025-03-01T00:00:00Z"
        assert rows[1]["observed_end"] == "2026-01-01T00:00:00Z"
        assert all(r["date_precision"] == r["period_type"] == "month" and r["time_status"] == "estimated" for r in rows)
        assert all(r["time_basis"] == "calendar_month_envelope_utc_encoding_not_incident_time" and r["source_timezone"] is None for r in rows)
        assert rows[0]["source_time_fields"] == {"year": "2025", "month": "February", "day": None, "weekday": "Monday", "hour": "8", "timestamp": None}
        self.record("half_open_months_do_not_invent_incident_day_or_timezone", {"february": [rows[0]["observed_start"], rows[0]["observed_end"]], "incident_day": None, "source_timezone": None})
        assert all(r["fatalities_reporting_cutoff"] == "2026-06-30" and r["hospitalised_reporting_cutoff"] == "2026-01-31" for r in rows)
        assert all(r["fatalities_completeness"] == r["hospitalised_completeness"] == "within_reporting_window" and r["revision_status"] == "may_be_revised" for r in rows)
        assert all(r["area_code"] is None and r["area_type"] is None and r["geography_version"] is None and r["area_assignment_method"] is None for r in rows)
        assert all(r["coordinate_accuracy_m"] is None and r["coordinate_accuracy_m_status"] == "unknown" for r in rows)
        self.record("cutoff_is_not_finality_and_names_are_not_area_codes", {"revision_status": "may_be_revised", "area_triple": None, "coordinate_accuracy_m": None})
        points = self.native("SELECT source_crash_id,ST_X(geometry) x,ST_Y(geometry) y FROM read_parquet(" + literal(accepted / "crash_event.parquet") + ") ORDER BY source_crash_id;")
        assert points == [{"source_crash_id": "0007", "x": 145.0, "y": -17.0}, {"source_crash_id": "0008", "x": 146.0, "y": -18.0}], points
        self.record("native_geoparquet_declared_gda2020_points", {"coordinates": points})
        manifest = self.verify(accepted)
        self.record("offline_manifest_closes_raw_terms_and_admission", {"manifest_verified": True, "input_count": len(manifest["inputs"])})
        repeat, _ = self.run("replay", base)
        assert self.rows(repeat) == rows and sha(repeat / "crash_event.parquet") == sha(accepted / "crash_event.parquet")
        self.record("identical_input_replay_is_deterministic", {"parquet_sha256": sha(accepted / "crash_event.parquet")})
        unsupported, unsupported_diag = self.run("unsupported-crs", self.job("unsupported-crs", rows=[raw_record("0010", 4)], crs="EPSG:4283"))
        assert self.rows(unsupported) == [] and unsupported_diag["exclusion_counts"]["unsupported_crs"] == 1
        unsupported_record = read(unsupported / "admission.json")["records"][0]
        assert unsupported_record["raw_record"]["Crash_Ref_Number"] == "0010" and unsupported_record["canonical_evidence"]["geometry"] is None
        self.verify(unsupported)
        self.record("four_record_fixture_has_two_locations_and_two_explicit_exclusions", {"source_records_across_two_source_crs_files": 4, "located": 2, "missing_coordinates": 1, "unsupported_crs": 1, "per_record_crs_invented": False})
        unknown, _ = self.run("missing-count", self.job("missing-count", lambda s: s["result"]["records"][0].update({"Count_Casualty_Hospitalised": None, "Count_Casualty_Total": None})))
        assert self.rows(unknown)[0]["hospitalised_casualties"] is None and self.rows(unknown)[0]["hospitalised_casualties_status"] == "unknown"
        assert self.rows(unknown)[0]["total_casualties"] is None and self.rows(unknown)[0]["fatalities"] == 1
        self.record("missing_count_remains_unknown_while_other_measure_survives", {"hospitalised": None, "hospitalised_status": "unknown", "fatalities": 1})
        same_point, _ = self.run("colocated-distinct-crashes", self.job("colocated", lambda s: s["result"]["records"][1].update({"Crash_Longitude": "145", "Crash_Latitude": "-17"})))
        assert len(self.rows(same_point)) == 2 and self.rows(same_point)[0]["geometry"] == self.rows(same_point)[1]["geometry"]
        self.record("distinct_crashes_at_identical_coordinates_are_not_deduplicated", {"crashes": 2, "distinct_locations": 1})
        coarse, _ = self.run("year-only", self.job("year-only", lambda s: s["result"]["records"][0].update({"Crash_Month": None})))
        coarse_row = self.rows(coarse)[0]
        assert coarse_row["date_precision"] == "year" and coarse_row["observed_start"] == "2025-01-01T00:00:00Z" and coarse_row["observed_end"] == "2026-01-01T00:00:00Z"
        assert coarse_row["time_basis"] == "calendar_year_envelope_utc_encoding_not_incident_time"
        self.record("missing_month_keeps_year_support", {"date_precision": "year", "source_month": None})
        cutoff_rows = [raw_record("jan", 1, 2026, "January"), raw_record("feb", 2, 2026, "February"), raw_record("jun", 3, 2026, "June"), raw_record("jul", 4, 2026, "July")]
        cutoff, _ = self.run("inclusive-cutoffs", self.job("cutoffs", year=2026, rows=cutoff_rows))
        by_id = {r["source_crash_id"]: r for r in self.rows(cutoff)}
        assert by_id["jan"]["hospitalised_completeness"] == "within_reporting_window" and by_id["feb"]["hospitalised_completeness"] == "beyond_reporting_cutoff"
        assert by_id["jun"]["fatalities_completeness"] == "within_reporting_window" and by_id["jul"]["fatalities_completeness"] == "beyond_reporting_cutoff"
        assert all(r["revision_status"] == "may_be_revised" for r in by_id.values())
        self.record("inclusive_reporting_cutoffs_and_beyond_window_are_distinct", {"hospitalised_last_month": "2026-01", "fatalities_last_month": "2026-06", "finality_inferred": False})
        precision, _ = self.run("exact-large-count", self.job("large-count", lambda s: s["result"]["records"][0].update({"Count_Casualty_Fatality": "9007199254740993", "Count_Casualty_Hospitalised": "0", "Count_Casualty_Total": "9007199254740993"})))
        assert self.rows(precision)[0]["fatalities"] == 9007199254740993
        exact = self.native("SELECT fatalities::VARCHAR n FROM read_parquet(" + literal(precision / "crash_event.parquet") + ") WHERE source_crash_id='0007';")[0]["n"]
        assert exact == "9007199254740993", exact
        self.record("bigint_counts_do_not_round_through_double", {"exact_integer": exact})
        for name, changes, reason in [
            ("unpaired-coordinate", {"Crash_Longitude": None}, "missing_coordinates"),
            ("nonfinite-coordinate", {"Crash_Longitude": "NaN"}, "invalid_coordinates"),
            ("out-of-range-coordinate", {"Crash_Latitude": "-91"}, "invalid_coordinates"),
            ("zero-coordinate-placeholder", {"Crash_Longitude": "0", "Crash_Latitude": "0"}, "invalid_coordinates"),
        ]:
            output, detail = self.run(name, self.job(name, lambda s, c=changes: s["result"]["records"][0].update(c)))
            assert len(self.rows(output)) == 1 and detail["exclusion_counts"][reason] >= 1
            rejected = next(r for r in read(output / "admission.json")["records"] if r["source_crash_id"] == "0007")
            assert rejected["admitted"] is False and rejected["location_status"] == reason and rejected["canonical_evidence"]["geometry"] is None
            self.record(name, {"location_status": reason, "raw_record_retained": True})
        snapshots = {p.relative_to(accepted).as_posix(): sha(p) for p in accepted.rglob("*") if p.is_file()}
        def duplicate_id(s):
            s["result"]["records"][1]["Crash_Ref_Number"] = "0007"
        source_cases = [
            ("duplicate-crash-id", duplicate_id, "duplicate source crash ID"),
            ("extra-raw-field", lambda s: s["result"]["records"][0].update({"incident_timestamp": "2025-02-03T08:00:00Z"}), "source_schema_drift"),
            ("missing-raw-field", lambda s: s["result"]["records"][0].pop("Crash_Hour"), "source_schema_drift"),
            ("numeric-native-text", lambda s: s["result"]["records"][0].update({"Count_Casualty_Fatality": 1}), "native field must be text or null"),
            ("negative-unqualified-sentinel", lambda s: s["result"]["records"][0].update({"Count_Casualty_Hospitalised": "-9"}), "unqualified negative count"),
            ("fractional-count", lambda s: s["result"]["records"][0].update({"Count_Casualty_Fatality": "1.5"}), "count must be an exact nonnegative integer"),
            ("bigint-overflow", lambda s: s["result"]["records"][0].update({"Count_Casualty_Fatality": "9223372036854775808"}), "count exceeds signed BIGINT"),
            ("casualty-total-contradiction", lambda s: s["result"]["records"][0].update({"Count_Casualty_Total": "2"}), "casualty components disagree with total"),
            ("unrecognised-severity", lambda s: s["result"]["records"][0].update({"Crash_Severity": "Serious injury"}), "unqualified severity label"),
            ("invalid-month", lambda s: s["result"]["records"][0].update({"Crash_Month": "13"}), "unqualified month label"),
            ("record-outside-filter-year", lambda s: s["result"]["records"][0].update({"Crash_Year": "2024"}), "record differs from selected year/LGA"),
            ("record-outside-filter-lga", lambda s: s["result"]["records"][0].update({"Loc_Local_Government_Area": "Different Region"}), "record differs from selected year/LGA"),
            ("truncated-page", lambda s: s["result"].update({"total": 4}), "complete unestimated source response required"),
            ("estimated-total", lambda s: s["result"].update({"total_was_estimated": True}), "complete unestimated source response required"),
            ("noninitial-page", lambda s: s["result"].update({"offset": 500}), "complete unestimated source response required"),
            ("api-failure", lambda s: s.update({"success": False}), "CKAN response was not successful"),
            ("wrong-dictionary-type", lambda s: s["result"]["fields"][1].update({"type": "int"}), "unqualified dictionary type"),
            ("duplicate-dictionary-field", lambda s: s["result"]["fields"].append(copy.deepcopy(s["result"]["fields"][1])), "source dictionary field set differs"),
            ("wrong-resource", lambda s: s["result"].update({"resource_id": "unqualified-resource"}), "unqualified CKAN resource"),
        ]
        for name, edit, reason in source_cases:
            self.run(name, self.job(name, edit), reason)
        for name, edit, reason in [
            ("parameter-filter-disagreement", lambda j: j["parameters"].update({"expected_year": 2024}), "response filters differ from requested cohort"),
            ("raw-hash-mismatch", lambda j: j["assets"][0]["receipt"].update({"sha256": "0" * 64}), "source checksum mismatch"),
            ("source-not-admissible", lambda j: j["assets"][0]["receipt"].update({"analysis_eligibility": "conditional", "reuse_status": "conditional"}), "source licence/eligibility"),
            ("unsupported-extra-parameter", lambda j: j["parameters"].update({"assume_final": True}), "unknown field"),
        ]:
            job = self.job(name)
            edit(job)
            self.run(name, job, reason)
        assert snapshots == {p.relative_to(accepted).as_posix(): sha(p) for p in accepted.rglob("*") if p.is_file()}
        self.record("all_failed_candidates_leave_accepted_artifacts_unchanged", {"unchanged_files": len(snapshots)})
        return accepted

    def public(self, source_dir):
        source_dir = source_dir.resolve()
        job = {"operation": "corridor-import", "assets": [{"role": "crashes", "path": str(source_dir / "cairns-2025-page-000.json"), "receipt": read(source_dir / "source-receipt.json"), "terms_path": str(source_dir / "terms-snapshot.json")}], "dependencies": [], "parameters": {"expected_year": 2025, "expected_lga": "Cairns Region"}}
        output, diag = self.run("public-cairns-2025", job)
        rows = self.rows(output)
        assert len(rows) == 435 and diag["source_record_count"] == 435 and diag["nonspatial_record_count"] == 0
        assert len({r["source_crash_id"] for r in rows}) == 435 and len({r["geometry"] for r in rows}) == 408
        assert sum(r["fatalities"] for r in rows) == 5 and sum(r["hospitalised_casualties"] for r in rows) == 301 and sum(r["total_casualties"] for r in rows) == 557
        severity = {label: sum(r["severity_class"] == label for r in rows) for label in ("fatal", "hospitalisation", "medical_treatment", "minor_injury")}
        assert severity == {"fatal": 5, "hospitalisation": 256, "medical_treatment": 117, "minor_injury": 57}
        self.verify(output)
        self.record("public_complete_435_record_cohort_and_casualty_totals", {"crashes": 435, "distinct_coordinate_pairs": 408, "fatalities": 5, "hospitalised": 301, "total_casualties": 557, "severity": severity, "bundle": str(output / "bundle.json")})
        original = read(source_dir / "cairns-2025-page-000.json")["result"]["records"]
        assert [r["raw_record"] for r in read(output / "admission.json")["records"]] == original
        assert all(r["source_timezone"] is None and r["revision_status"] == "may_be_revised" and r["coordinate_accuracy_m"] is None and r["area_code"] is None for r in rows)
        point = self.native("SELECT ST_X(geometry) x,ST_Y(geometry) y FROM read_parquet(" + literal(output / "crash_event.parquet") + ") WHERE source_crash_id='94611';")[0]
        assert abs(point["x"] - 145.744758697503) < 1e-12 and abs(point["y"] + 16.9998487347865) < 1e-12, point
        self.record("public_original_fields_native_point_and_uncertainties_preserved", {"source_crash_id": "94611", "point": point, "row_finality_inferred": False, "incident_day_invented": False})
        for name, changes, field in [
            ("public-license-relabel", {"licence_name": "CC0-1.0", "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/"}, "licence_name"),
            ("public-attribution-erasure", {"attribution": "Public domain; no attribution required"}, "attribution"),
            ("public-redistribution-relabel", {"redistribution_status": "conditional"}, "redistribution_status"),
            ("public-crs-relabel", {"source_crs": "EPSG:4326"}, "source_crs"),
            ("public-release-relabel", {"release_label": "Final January2027 data"}, "release_label"),
        ]:
            candidate = copy.deepcopy(job)
            candidate["assets"][0]["receipt"].update(changes)
            self.run(name, candidate, "qualified public receipt requires canonical " + field)
        substituted = copy.deepcopy(job)
        asset = substituted["assets"][0]
        asset["terms_path"] = asset["path"]
        asset["receipt"]["terms_sha256"] = asset["receipt"]["sha256"]
        self.run("public-terms-substitution", substituted, "qualified public receipt requires canonical terms_sha256")
        return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--public-source-dir", type=Path)
    parser.add_argument("--public-only", action="store_true")
    args = parser.parse_args()
    if args.public_only and not args.public_source_dir:
        parser.error("--public-only requires --public-source-dir")
    q = Qualification(args.binary, args.runtime, args.output)
    accepted = None if args.public_only else q.synthetic()
    public = q.public(args.public_source_dir) if args.public_source_dir else None
    result = {"status": "passed", "case_count": len(q.cases), "cases": q.cases, "binary_sha256": sha(q.binary), "runtime_sha256": sha(q.runtime), "synthetic_bundle": str(accepted / "bundle.json") if accepted else None, "public_bundle": str(public / "bundle.json") if public else None, "network_acquisition": False}
    save(q.output / "qualification.json", result)
    print(json.dumps({key: value for key, value in result.items() if key != "cases"}), flush=True)


if __name__ == "__main__":
    main()
