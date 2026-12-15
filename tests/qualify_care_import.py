#!/usr/bin/env python3
"""Bounded native acceptance of MyHospitals/QSpatial import; no acquisition.

This development driver creates explicitly synthetic public-source shapes,
executes the Rust CLI offline, and checks independently stated point/identity
oracles. Production geometry operations remain in native DuckDB/GDAL.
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


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def unit(code, name, closed=False, private=False, coordinates=True):
    return {
        "reporting_unit_code": code, "reporting_unit_name": name,
        "reporting_unit_type": {"reporting_unit_type_code": "H", "reporting_unit_type_name": "Hospital"},
        "alternative_names": [], "closed": closed, "private": private,
        "latitude": -17.0 if coordinates else None,
        "longitude": 145.0 if coordinates else None,
        "mapped_reporting_units": [], "meta_tags": [],
    }


def receipt(path, role, crs):
    digest = sha(path)
    return {
        "schema_version": "0.1.0", "source_release_id": "SYNTHETIC_CARE_" + role + "_" + digest[:16],
        "source_id": "SYNTHETIC_CARE_" + role, "publisher": "Explicitly synthetic qualification fixture",
        "landing_url": "urn:synthetic:care-import:" + role, "asset_uri": Path(path).resolve().as_uri(),
        "release_label": "Synthetic schema and identity qualification; not real hospitals",
        "retrieved_at": "2026-12-15T00:00:00Z", "published_at": None,
        "observed_start": None, "observed_end": None, "reference_period": "synthetic; validity unknown",
        "period_type": "unknown", "date_precision": "unknown", "sha256": digest,
        "source_crs": crs, "native_geography": "Synthetic hospital reporting units and test rectangles",
        "native_resolution": "Synthetic support only", "licence_name": "Synthetic test data",
        "licence_url": None, "terms_sha256": digest,
        "attribution": "Digital Health Equity synthetic qualification; no real facility claim",
        "receipt_status": "verified_asset", "analysis_eligibility": "eligible",
        "analysis_eligibility_reason": "Synthetic contract and native execution acceptance only",
        "access_status": "synthetic", "reuse_status": "permitted", "redistribution_status": "permitted",
        "evidence_url": "urn:synthetic:care-import:" + role,
        "limitations": "Synthetic fixtures are not source evidence or clinical advice",
    }


class Qualification:
    def __init__(self, binary, runtime, output):
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        for directory in ("jobs", "sources", "failed-candidates"):
            (self.output / directory).mkdir()
        self.binary = self.output / "dhe-under-test"
        shutil.copy2(binary.resolve(), self.binary)
        self.runtime = runtime.resolve()
        self.config = read(self.runtime)
        self.cases = []
        self.source = self.fixtures()

    def native(self, sql):
        prefix = "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET threads=1; LOAD " + literal(self.config["spatial"]["path"]) + "; "
        result = subprocess.run([self.config["tools"]["duckdb"]["path"], "-no-init", "-json", ":memory:", "-c", prefix + sql], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout or "[]")

    def fixtures(self):
        # Rectangle1 projected centre is exactly (1600100,-1749900)m.
        # Rectangle2 projected centre is exactly (1601100,-1749900)m.
        rectangles = self.native("SELECT i,ST_AsGeoJSON(ST_Transform(ST_MakeEnvelope(1600000+i*1000,-1750000,1600200+i*1000,-1749800),'EPSG:9473','EPSG:7844',always_xy:=true)) AS geometry FROM range(2) t(i);")
        attributes = []
        for i, name in enumerate(("Alpha Hospital", "Beta Hospital")):
            attributes.append({
                "objectid": i + 1, "feature_type": "Health and Medical Facility", "function": "Public Hospital",
                "name": name, "attribute_source": "Synthetic fixture", "attribute_date": 1577836800000,
                "additional_names": None, "add_names_source": None, "feature_source": "Synthetic fixture",
                "feature_date": 1546300800000, "operational_status": "Operational", "pfi": "SYN_PFI_" + str(i + 1),
                "ufi": "SYN_UFI_" + str(i + 1), "dimension_m2": 40000.0, "upper_scale": 25000,
                "text_note": None, "add_information": None, "globalid": "{00000000-0000-0000-0000-00000000000" + str(i + 1) + "}",
            })
        fields = []
        for key, value in attributes[0].items():
            kind = "esriFieldTypeString"
            if key == "objectid": kind = "esriFieldTypeOID"
            elif key.endswith("_date"): kind = "esriFieldTypeDate"
            elif key == "upper_scale": kind = "esriFieldTypeInteger"
            elif key == "dimension_m2": kind = "esriFieldTypeDouble"
            elif key == "globalid": kind = "esriFieldTypeGlobalID"
            fields.append({"name": key, "type": kind, "alias": key})
        locations = {
            "objectIdFieldName": "objectid", "globalIdFieldName": "globalid", "geometryType": "esriGeometryPolygon",
            "spatialReference": {"wkid": 7844, "latestWkid": 7844}, "fields": fields,
            "features": [{"attributes": attributes[i], "geometry": {"rings": (r["geometry"] if isinstance(r["geometry"], dict) else json.loads(r["geometry"]))["coordinates"]}} for i, r in enumerate(rectangles)],
        }
        hospitals = {"result": [unit("SYN_A", "Alpha Hospital"), unit("SYN_B", "Beta Hospital", coordinates=False), unit("SYN_C", "Closed Unlocated Hospital", closed=True, coordinates=False), unit("SYN_D", "Private Unlocated Hospital", private=True), unit("SYN_OUT", "Unselected Closed Hospital", closed=True, coordinates=False)],
                     "version_information": {"api_version": "1.6.4.0", "data_version": 2026120902, "date_uploaded": "2026-12-09T00:00:00", "requested_time_stamp": "2026-12-15T14:40:45+11:00"}}
        mapping = {"schema_version": "0.1.0", "kind": "myhospitals_qspatial_identity_mapping", "hospital_source_sha256": "", "location_source_sha256": "", "method": "reviewed_exact_identity", "location_method": "projected_point_on_surface_EPSG9473_to_7844", "entries": [
            {"reporting_unit_code": code, "reporting_unit_name": name, "pfi": attributes[i]["pfi"], "ufi": attributes[i]["ufi"], "location_name": name, "match_basis": "exact_name", "evidence_ids": []}
            for i, (code, name) in enumerate((("SYN_A", "Alpha Hospital"), ("SYN_B", "Beta Hospital")))], "evidence": []}
        return {"hospitals": hospitals, "locations": locations, "mapping": mapping}

    def job(self, name="base", edit=None, mapping=True):
        source = copy.deepcopy(self.source)
        if edit: edit(source)
        assets = []
        for role in ("hospitals", "locations") if mapping else ("hospitals",):
            path = self.output / "sources" / (name + "-" + role + ".json")
            save(path, source[role])
            assets.append({"role": role, "path": str(path), "receipt": receipt(path, role, "EPSG:7844" if role == "locations" else None)})
        if mapping:
            source["mapping"]["hospital_source_sha256"] = assets[0]["receipt"]["sha256"]
            source["mapping"]["location_source_sha256"] = assets[1]["receipt"]["sha256"]
            path = self.output / "sources" / (name + "-mapping.json")
            save(path, source["mapping"])
            assets.append({"role": "mapping", "path": str(path), "receipt": receipt(path, "mapping", None)})
        return {"operation": "care-import", "assets": assets, "dependencies": [], "parameters": {"selected_codes": ["SYN_A", "SYN_B", "SYN_C", "SYN_D"]}}

    def run(self, name, job, error=None):
        path = self.output / "jobs" / (name + ".json")
        save(path, job)
        destination = self.output / name
        command = [str(self.binary), "--runtime", str(self.runtime), "--offline", "run", "--job", str(path), "--output", str(destination)]
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        (self.output / "jobs" / (name + ".stdout")).write_text(result.stdout)
        (self.output / "jobs" / (name + ".stderr")).write_text(result.stderr)
        if error:
            assert result.returncode != 0, name + ": invalid input accepted"
            assert error in result.stderr, (name, error, result.stderr)
            assert not destination.exists(), name + ": rejected output published"
            save(self.output / "failed-candidates" / (name + ".json"), {"candidate": name, "status": "rejected", "job_sha256": sha(path), "expected_reason": error, "stderr": result.stderr, "published_output": False})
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

    def rows(self, output):
        return read(output / "bundle.json")["tables"]["facility"]["rows"]

    def verify(self, output):
        result = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify", "--input", str(output / "manifest.json")], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        manifest = read(output / "manifest.json")
        assert any(a["path"] == "admission.json" for a in manifest["parameters"]["artifact_files"])
        assert len(manifest["inputs"]) == len(read(output / "input-receipts.json"))
        return manifest

    def synthetic(self):
        base = self.job()
        accepted, diag = self.run("accepted", base)
        rows = self.rows(accepted)
        assert len(rows) == 2 and [r["source_facility_id"] for r in rows] == ["SYN_A", "SYN_B"], rows
        assert diag["source_record_count"] == 5 and diag["selected_record_count"] == 4 and diag["unlocated_selected_count"] == 2
        assert diag["selected_closed_count"] == 1 and diag["source_closed_count"] == 2 and diag["selected_private_count"] == 1
        admission = read(accepted / "admission.json")
        assert len(admission["records"]) == 5
        missing = {r["reporting_unit_code"]: r for r in admission["records"] if not r["admitted"]}
        assert missing["SYN_C"]["raw_hospital"]["closed"] is True
        assert missing["SYN_OUT"]["reason"] == "not_selected"
        self.record("bounded_selection_and_raw_exclusions", {"source": 5, "selected": 4, "canonical": 2, "unlocated_selected": 2})
        unknown = ("capability_code", "telehealth_modality", "opening_hours", "verification_date", "valid_from", "valid_to", "location_accuracy_m")
        assert all(all(r[k] is None for k in unknown) for r in rows)
        assert all(r["hours_status"] == r["capability_status"] == r["location_accuracy_m_status"] == "unknown" for r in rows)
        assert all(r["operational_status"] == "not_marked_closed" and r["service_type"] == "hospital" for r in rows)
        assert admission["hospital_version_information"]["date_uploaded"] == "2026-12-09T00:00:00"
        self.record("no_readiness_hours_accuracy_or_verification_invention", {"capabilities": None, "hours": None, "dates": None, "dataset_upload_retained": True})
        assert rows[0]["facility_id"] == "AIHW_MYHOSPITALS:SYN_A"
        assert rows[0]["source_service_id"] == "SYN_A" and rows[0]["source_location_id"] == "QSPATIAL:SYN_PFI_1"
        self.record("stable_hospital_identity_with_explicit_source_location", {"facility_id": rows[0]["facility_id"], "source_location_id": rows[0]["source_location_id"]})
        projected = self.native("SELECT source_facility_id,ST_X(ST_Transform(geometry,'EPSG:7844','EPSG:9473',always_xy:=true)) x,ST_Y(ST_Transform(geometry,'EPSG:7844','EPSG:9473',always_xy:=true)) y FROM read_parquet(" + literal(accepted / "facility.parquet") + ") ORDER BY source_facility_id;")
        for i, point in enumerate(projected):
            assert abs(point["x"] - (1600100 + i * 1000)) < 0.0001 and abs(point["y"] + 1749900) < 0.0001, point
        self.record("native_projected_rectangle_centre_known_answer", {"projected_centres_m": [[1600100, -1749900], [1601100, -1749900]], "tolerance_m": 0.0001})
        manifest = self.verify(accepted)
        assert len(manifest["inputs"]) == 3
        assert set(i["source_release_id"] for i in manifest["inputs"]) == set(a["receipt"]["source_release_id"] for a in base["assets"])
        self.record("complete_three_source_and_terms_closure", {"inputs": 3, "manifest_verified": True})
        repeat, _ = self.run("identical-replay", base)
        assert self.rows(repeat) == rows
        assert sha(repeat / "facility.parquet") == sha(accepted / "facility.parquet")
        self.record("identical_replay_is_deterministic", {"facility_parquet_sha256": sha(accepted / "facility.parquet")})
        unlocated, diag = self.run("no-location-source", self.job("metadata-only", mapping=False))
        assert self.rows(unlocated) == [] and diag["unlocated_selected_count"] == 4
        self.verify(unlocated)
        self.record("undeclared_raw_datum_cannot_create_geometry", {"facility_rows": 0, "selected_retained": 4})
        closed, _ = self.run("located-closed", self.job("located-closed", lambda s: s["hospitals"]["result"][0].update({"closed": True})))
        assert self.rows(closed)[0]["operational_status"] == "closed" and len(self.rows(closed)) == 2
        self.record("located_closed_rows_are_retained_historical", {"rows": 2, "closed": 1})
        # Different source reporting units may share one admitted location.
        def colocate(source):
            source["hospitals"]["result"][1]["reporting_unit_name"] = "Alpha Hospital"
            source["mapping"]["entries"][1].update({"reporting_unit_name": "Alpha Hospital", "location_name": "Alpha Hospital", "pfi": "SYN_PFI_1", "ufi": "SYN_UFI_1"})
        colocated, _ = self.run("colocated-units", self.job("colocated", colocate))
        cr = self.rows(colocated)
        assert len(cr) == 2 and cr[0]["facility_id"] != cr[1]["facility_id"] and cr[0]["geometry"] == cr[1]["geometry"]
        self.record("colocated_reporting_units_keep_distinct_identities", {"units": 2, "locations": 1})
        def alias(source):
            source["locations"]["features"][1]["attributes"]["name"] = "Beta Multipurpose Health Service"
            statement = "Beta Multipurpose Health Service (Beta Hospital)"
            document = "<html>\r\n<p>" + statement + "</p>\r\n</html>"
            source["mapping"]["entries"][1].update({"location_name": "Beta Multipurpose Health Service", "match_basis": "official_alias", "evidence_ids": ["alias"]})
            source["mapping"]["evidence"] = [{"evidence_id": "alias", "url": "urn:synthetic:official-alias", "document_sha256": hashlib.sha256(document.encode()).hexdigest(), "document_utf8": document, "statement": statement}]
        aliased, _ = self.run("official-alias", self.job("alias", alias))
        assert len(self.rows(aliased)) == 2
        self.record("official_alias_requires_embedded_hashed_evidence", {"matched_rows": 2})
        def move(source):
            # Preserve same stable facility identity; revise footprint part ID.
            source["locations"]["features"][0]["attributes"]["ufi"] = "SYN_UFI_REVISED"
            source["mapping"]["entries"][0]["ufi"] = "SYN_UFI_REVISED"
        revised, _ = self.run("revised-location", self.job("revision", move))
        rr = self.rows(revised)[0]
        assert rr["facility_id"] == rows[0]["facility_id"] and rr["facility_version"] != rows[0]["facility_version"]
        self.record("location_revision_changes_version_not_identity", {"stable_id": rr["facility_id"], "distinct_version": True})
        def normalized_alias_bytes(source):
            alias(source)
            source["mapping"]["evidence"][0]["document_utf8"] = source["mapping"]["evidence"][0]["document_utf8"].replace("\r\n", "\n")

        def wrong_alias_statement(source):
            alias(source)
            e = source["mapping"]["evidence"][0]
            e["statement"] = e["statement"].replace("(Beta Hospital)", "(Different Hospital)")
            e["document_utf8"] = e["document_utf8"].replace("(Beta Hospital)", "(Different Hospital)")
            e["document_sha256"] = hashlib.sha256(e["document_utf8"].encode()).hexdigest()

        def foreign_alias_page(source):
            alias(source)
            source["mapping"]["evidence"][0]["url"] = "https://example.invalid/not-an-official-source"

        def wrong_mapping_input_hash(job):
            asset = next(a for a in job["assets"] if a["role"] == "mapping")
            value = read(asset["path"])
            value["hospital_source_sha256"] = "0" * 64
            save(asset["path"], value)
            asset["receipt"] = receipt(Path(asset["path"]), "mapping", None)

        cases = [
            ("normalised-alias-bytes", normalized_alias_bytes, "identity evidence bytes/statement not verified"),
            ("wrong-alias-statement", wrong_alias_statement, "official alias statement does not establish"),
            ("foreign-alias-page", foreign_alias_page, "identity alias evidence must identify"),
            ("string-closed", lambda s: s["hospitals"]["result"][0].update({"closed": "false"}), "source_schema_drift"),
            ("extra-hospital-field", lambda s: s["hospitals"]["result"][0].update({"opening_hours": "24/7"}), "source_schema_drift"),
            ("duplicate-hospital-id", lambda s: s["hospitals"]["result"].append(copy.deepcopy(s["hospitals"]["result"][0])), "duplicate hospital reporting_unit_code"),
            ("nonhospital-unit", lambda s: s["hospitals"]["result"][0]["reporting_unit_type"].update({"reporting_unit_type_code": "PHN"}), "source contains a nonhospital reporting unit"),
            ("wrong-name-map", lambda s: s["mapping"]["entries"][0].update({"reporting_unit_name": "Unrelated Hospital"}), "mapping hospital identity mismatch"),
            ("wrong-location-id", lambda s: s["mapping"]["entries"][0].update({"pfi": "NOT_FOUND"}), "mapping location identity missing"),
            ("duplicate-map", lambda s: s["mapping"]["entries"].append(copy.deepcopy(s["mapping"]["entries"][0])), "duplicate mapping hospital code"),
            ("fuzzy-map", lambda s: s["mapping"]["entries"][0].update({"match_basis": "fuzzy_name"}), "unqualified identity match basis"),
            ("no-alias-proof", lambda s: s["mapping"]["entries"][0].update({"match_basis": "official_alias"}), "official alias requires evidence"),
            ("duplicate-location", lambda s: s["locations"]["features"].append(copy.deepcopy(s["locations"]["features"][0])), "duplicate location PFI/UFI"),
            ("wrong-crs", lambda s: s["locations"]["spatialReference"].update({"wkid": 4326,"latestWkid":4326}), "location source CRS must be EPSG:7844"),
            ("truncated-source", lambda s: s["locations"].update({"exceededTransferLimit": True}), "truncated location source"),
            ("null-polygon", lambda s: s["locations"]["features"][0].update({"geometry": None}), "location geometry requires 2D rings"),
            ("three-dimensional", lambda s: [p.append(7) for p in s["locations"]["features"][0]["geometry"]["rings"][0]], "location geometry requires 2D rings"),
            ("invalid-polygon", lambda s: s["locations"]["features"][0]["geometry"].update({"rings": [[[145.0,-17.0],[145.2,-16.8],[145.0,-16.8],[145.2,-17.0],[145.0,-17.0]]]}), "invalid native hospital footprint"),
            ("nonhospital-footprint", lambda s: s["locations"]["features"][0]["attributes"].update({"function": "Ambulance Station"}), "location is not a public hospital footprint"),
        ]
        snapshots = {p.relative_to(accepted).as_posix(): sha(p) for p in accepted.rglob("*") if p.is_file()}
        for name, edit, error in cases:
            self.run(name, self.job(name, edit), error)
        for name, edit, error in [
            ("wrong-mapping-input-hash", wrong_mapping_input_hash, "mapping input hashes differ"),
            ("invented-api-datum", lambda j: j["assets"][0]["receipt"].update({"source_crs": "EPSG:7844"}), "MyHospitals native coordinate datum is not qualified"),
            ("missing-selected", lambda j: j["parameters"]["selected_codes"].append("UNKNOWN"), "selected hospital code not present"),
            ("duplicate-selected", lambda j: j["parameters"]["selected_codes"].append("SYN_A"), "duplicate selected code"),
            ("missing-map-asset", lambda j: j["assets"].pop(), "locations and mapping assets must be supplied together"),
            ("raw-hash-mismatch", lambda j: j["assets"][0]["receipt"].update({"sha256": "0" * 64}), "source checksum mismatch"),
            ("wrong-receipt-crs", lambda j: j["assets"][1]["receipt"].update({"source_crs": "EPSG:4326"}), "location receipt CRS must be EPSG:7844"),
            ("licence-unavailable", lambda j: j["assets"][0]["receipt"].update({"analysis_eligibility": "conditional", "reuse_status": "conditional"}), "source licence/eligibility"),
        ]:
            candidate = self.job(name)
            edit(candidate)
            self.run(name, candidate, error)
        assert snapshots == {p.relative_to(accepted).as_posix(): sha(p) for p in accepted.rglob("*") if p.is_file()}
        self.record("failed_candidates_preserve_accepted_output", {"artifacts_unchanged": len(snapshots)})
        return accepted

    def public(self, job_path):
        job = read(job_path)
        for asset in job["assets"]:
            for key in ("path", "terms_path"):
                if key in asset:
                    p = Path(asset[key])
                    asset[key] = str((job_path.parent / p).resolve()) if not p.is_absolute() else str(p)
        output, diagnostics = self.run("public-myhospitals-qspatial", job)
        rows = self.rows(output)
        assert {r["source_facility_id"] for r in rows} == {"H0494", "H0503", "H0504", "H0502", "H0491"}
        assert len(rows) == 5 and all(r["operational_status"] == "not_marked_closed" for r in rows)
        assert all(r["opening_hours"] is None and r["verification_date"] is None and r["location_accuracy_m"] is None for r in rows)
        assert diagnostics["source_record_count"] == 1168 and diagnostics["source_closed_count"] == 46
        self.verify(output)
        self.record("public_five_hospital_metadata_and_location_admission", {"facility_rows": 5, "source_rows": 1168, "source_closed_rows": 46, "bundle": str(output / "bundle.json")})
        point = self.native("SELECT ST_X(geometry) x,ST_Y(geometry) y FROM read_parquet(" + literal(output / "facility.parquet") + ") WHERE source_facility_id='H0494';")[0]
        assert abs(point["x"] - 145.7686850141422) < 1e-10 and abs(point["y"] + 16.91272834895485) < 1e-10
        self.record("public_cairns_modelled_site_point_snapshot_oracle", {"longitude": point["x"], "latitude": point["y"], "entrance_claim": False})
        for name, role, changes, field in [
            ("hospital-licence-relabel", "hospitals", {"licence_name": "CC0-1.0", "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/"}, "licence_name"),
            ("hospital-redistribution-upgrade", "hospitals", {"redistribution_status": "permitted"}, "redistribution_status"),
            ("location-licence-relabel", "locations", {"licence_name": "CC0-1.0", "licence_url": "https://creativecommons.org/publicdomain/zero/1.0/"}, "licence_name"),
            ("mapping-redistribution-upgrade", "mapping", {"redistribution_status": "permitted"}, "redistribution_status"),
            ("hospital-attribution-erasure", "hospitals", {"attribution": "Public domain; no attribution required."}, "attribution"),
        ]:
            candidate = copy.deepcopy(job)
            next(a for a in candidate["assets"] if a["role"] == role)["receipt"].update(changes)
            self.run("public-" + name, candidate, "qualified " + role + " terms require canonical " + field)
        substituted = copy.deepcopy(job)
        asset = next(a for a in substituted["assets"] if a["role"] == "hospitals")
        asset["terms_path"] = asset["path"]
        asset["receipt"]["terms_sha256"] = asset["receipt"]["sha256"]
        self.run("public-hospital-terms-substitution", substituted, "qualified hospitals terms require canonical terms_sha256")
        return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary", type=Path, required=True)
    p.add_argument("--runtime", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--public-job", type=Path)
    p.add_argument("--public-only", action="store_true", help="Run only the two real-source checks and six pinned-rights rejection cases")
    a = p.parse_args()
    if a.public_only and not a.public_job:
        p.error("--public-only requires --public-job")
    q = Qualification(a.binary, a.runtime, a.output)
    accepted = None if a.public_only else q.synthetic()
    public = q.public(a.public_job.resolve()) if a.public_job else None
    summary = {"status": "passed", "cases": q.cases, "case_count": len(q.cases), "binary_sha256": sha(q.binary), "runtime_sha256": sha(q.runtime), "synthetic_bundle": str(accepted / "bundle.json") if accepted else None, "public_bundle": str(public / "bundle.json") if public else None, "network_acquisition": False}
    save(q.output / "qualification.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "cases"}), flush=True)


if __name__ == "__main__":
    main()
