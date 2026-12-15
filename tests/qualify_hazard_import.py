#!/usr/bin/env python3
"""Native CLI qualification for the bounded GA historical-fire importer.

Synthetic EsriJSON comes first. The optional real source was acquired separately;
this driver has no network acquisition and writes no repository fixtures.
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
OPERATION = "+proj=pipeline +step +proj=axisswap +order=2,1 +step +proj=unitconvert +xy_in=deg +xy_out=rad +step +proj=push +v_3 +step +proj=cart +ellps=GRS80 +step +proj=helmert +x=0.06155 +y=-0.01087 +z=-0.04019 +rx=-0.0394924 +ry=-0.0327221 +rz=-0.0328979 +s=-0.009994 +convention=coordinate_frame +step +inv +proj=cart +ellps=GRS80 +step +proj=pop +v_3 +step +proj=unitconvert +xy_in=rad +xy_out=deg +step +proj=axisswap +order=2,1"
NATIVE_FIELDS = [
    ("objectid", "esriFieldTypeOID", None), ("fire_id", "esriFieldTypeString", 200),
    ("fire_name", "esriFieldTypeString", 255), ("ignition_date", "esriFieldTypeDate", 8),
    ("capture_date", "esriFieldTypeString", 200), ("extinguish_date", "esriFieldTypeDate", 8),
    ("fire_type", "esriFieldTypeString", 50), ("ignition_cause", "esriFieldTypeString", 200),
    ("capt_method", "esriFieldTypeString", 200), ("area_ha", "esriFieldTypeDouble", None),
    ("perim_km", "esriFieldTypeDouble", None), ("state", "esriFieldTypeString", 200),
    ("agency", "esriFieldTypeString", 50), ("globalid", "esriFieldTypeGlobalID", 38),
    ("Shape__Area", "esriFieldTypeDouble", None), ("Shape__Length", "esriFieldTypeDouble", None),
]


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def feature(oid=7, fire_type="Bushfire", offset=0.0):
    x, y = 153.041099 + offset, -27.491391
    return {"attributes": {
        "objectid": oid, "fire_id": None, "fire_name": "Synthetic/P/2021/" + str(oid),
        "ignition_date": 1609459200000, "capture_date": None, "extinguish_date": 1609545600000,
        "fire_type": fire_type, "ignition_cause": None, "capt_method": None,
        "area_ha": 0, "perim_km": 0, "state": "QLD (Queensland)", "agency": "Synthetic QPWS-shaped fixture",
        "globalid": f"{oid:08d}-0000-0000-0000-000000000000", "Shape__Area": 0.000001, "Shape__Length": 0.004,
    }, "geometry": {"rings": [[[x, y], [x, y + 0.001], [x + 0.001, y + 0.001], [x + 0.001, y], [x, y]]]}}


def source_response():
    features = [feature(7), feature(8, "Prescribed Burn", 0.02), feature(9, "Unknown", 0.04)]
    invalid = feature(10, "Prescribed Burn", 0.06)
    invalid["geometry"] = {"rings": [[[153.1, -27.5], [153.11, -27.49], [153.1, -27.49], [153.11, -27.5], [153.1, -27.5]]]}
    reversed_time = feature(11, "Bushfire", 0.08)
    reversed_time["attributes"]["extinguish_date"] = 1609372800000
    missing = feature(12, "Bushfire", 0.10)
    missing["geometry"] = None
    features.extend([invalid, reversed_time, missing])
    fields = []
    for name, kind, length in NATIVE_FIELDS:
        field = {"name": name, "type": kind, "alias": "OBJECTID" if name == "objectid" else name,
                 "sqlType": "sqlTypeOther", "domain": None, "defaultValue": None}
        if length is not None:
            field["length"] = length
        fields.append(field)
    return {
        "objectIdFieldName": "objectid", "uniqueIdField": {"name": "objectid", "isSystemMaintained": True},
        "globalIdFieldName": "globalid", "geometryProperties": {
            "shapeAreaFieldName": "Shape__Area", "shapeLengthFieldName": "Shape__Length", "units": "esriDecimalDegrees"},
        "geometryType": "esriGeometryPolygon", "spatialReference": {"wkid": 4283, "latestWkid": 4283},
        "fields": fields, "features": features,
    }


def receipt(path):
    digest = sha(path)
    return {
        "schema_version": "0.1.0", "source_release_id": "SYNTHETIC_GA_FIRE_HISTORY_" + digest[:16],
        "source_id": "SYNTHETIC_GA_FIRE_HISTORY", "publisher": "Explicitly synthetic qualification fixture",
        "landing_url": "urn:synthetic:ga-fire-history", "asset_uri": Path(path).resolve().as_uri(),
        "release_label": "Synthetic GA EsriJSON wire schema; not real hazard evidence", "retrieved_at": "2026-12-15T00:00:00Z",
        "published_at": None, "observed_start": None, "observed_end": None,
        "reference_period": "Synthetic2021 UTC publisher-shaped dates; precision not inferred", "period_type": "multi_year", "date_precision": "unknown",
        "sha256": digest, "source_crs": "EPSG:4283", "native_geography": "Synthetic GDA94 fire-feature polygons",
        "native_resolution": "Source-feature proxy, unknown boundary/time precision", "licence_name": "Synthetic test data", "licence_url": None,
        "terms_sha256": digest, "attribution": "Digital Health Equity synthetic qualification; no real fire claim",
        "receipt_status": "verified_asset", "analysis_eligibility": "eligible", "analysis_eligibility_reason": "Synthetic contract and native acceptance only",
        "access_status": "synthetic", "reuse_status": "permitted", "redistribution_status": "permitted",
        "evidence_url": "urn:synthetic:ga-fire-history", "limitations": "Synthetic fixture only; no failure or outage inference",
    }


def parameters(count):
    return {"expected_layer_id": 3, "expected_state": "QLD (Queensland)", "expected_feature_count": count,
            "coordinate_operation": OPERATION, "operation_accuracy_m": 0.01, "operation_ballpark": False,
            "operation_evidence": "urn:dhe:qualified-proj:EPSG8048"}


class Qualification:
    def __init__(self, binary, runtime, output):
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        for name in ["jobs", "sources", "failed-candidates"]:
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

    def job(self, name, edit=None):
        raw = source_response()
        if edit:
            edit(raw)
        path = self.output / "sources" / (name + ".json")
        save(path, raw)
        return {"operation": "disaster-import-hazard", "assets": [{"role": "fires", "path": str(path), "receipt": receipt(path)}],
                "dependencies": [], "parameters": parameters(len(raw["features"]))}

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
            assert not destination.exists(), name + ": failed candidate published output"
            save(self.output / "failed-candidates" / (name + ".json"), {"status": "rejected", "job_sha256": sha(path), "expected_reason": error,
                                                                      "stderr": result.stderr, "published_output": False})
            self.record(name, {"rejected": error})
            return None
        assert result.returncode == 0, (name, result.stderr)
        result_json = json.loads(result.stdout)
        assert result_json["status"] == "passed", result_json
        return destination, result_json["diagnostics"]

    def record(self, name, detail):
        result = {"case": name, "status": "passed", "detail": detail}
        self.cases.append(result)
        print(json.dumps(result), flush=True)

    @staticmethod
    def rows(directory):
        return read(directory / "bundle.json")["tables"]["hazard_extent"]["rows"]

    def verify(self, directory):
        result = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify", "--input", str(directory / "manifest.json")], cwd=ROOT, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        manifest = read(directory / "manifest.json")
        assert any(x["path"] == "admission.json" for x in manifest["parameters"]["artifact_files"])
        assert any(x["path"] == "native-operation.json" for x in manifest["parameters"]["artifact_files"])
        assert len(manifest["inputs"]) == 1
        return manifest

    def synthetic(self):
        base = self.job("base")
        output, diag = self.run("accepted", base)
        rows = self.rows(output)
        assert len(rows) == 3 and diag["source_feature_count"] == 6 and diag["admitted_feature_count"] == 3
        audit = read(output / "admission.json")
        assert len(audit["records"]) == 6
        assert [r["raw_feature"] for r in audit["records"]] == read(base["assets"][0]["path"])["features"]
        assert diag["exclusion_counts"]["invalid_geometry"] == 1 and diag["exclusion_counts"]["invalid_interval"] == 1 and diag["exclusion_counts"]["missing_geometry"] == 1
        self.record("complete_six_feature_audit_three_admitted_three_exclusions", diag)
        by_oid = {r["source_properties"]["objectid"]: r for r in rows}
        assert set(by_oid) == {7, 8, 9}
        assert [by_oid[x]["fire_type"] for x in [7, 8, 9]] == ["bushfire", "prescribed_burn", "unknown"]
        assert by_oid[9]["fire_type_raw"] == "Unknown" and "/P/" in by_oid[9]["source_properties"]["fire_name"]
        assert all(r["identity_kind"] == "source_feature_proxy" and r["source_event_id"] is None for r in rows)
        assert by_oid[7]["feature_id"] == "3:7:00000007-0000-0000-0000-000000000000"
        self.record("feature_proxy_ids_and_three_fire_types_preserved", {"source_event_ids": None, "unknown_not_inferred_from_name": True, "feature_id": by_oid[7]["feature_id"]})
        assert all(r["evidence_kind"] == "observed_extent" and r["observation_state"] == "positive_extent" for r in rows)
        assert all(r["scenario_id"] is None and r["scenario_horizon_year"] is None and r["scenario_horizon_year_status"] == "not_applicable" for r in rows)
        assert all(r["annual_exceedance_probability"] is None and r["annual_exceedance_probability_status"] == "not_applicable" for r in rows)
        assert all(r["severity_value"] is None and r["severity_value_status"] == "unknown" and r["severity_unit"] is None for r in rows)
        assert all(r["coordinate_accuracy_m"] is None and r["coordinate_accuracy_m_status"] == "unknown" and r["native_resolution_m"] is None and r["native_resolution_m_status"] == "unknown" for r in rows)
        self.record("historical_extent_does_not_create_failure_probability_or_precision", {"evidence_kind": "observed_extent", "aep": None, "severity": None, "coordinate_accuracy": None})
        assert by_oid[7]["observed_start"] == "2021-01-01T00:00:00Z" and by_oid[7]["observed_end"] == "2021-01-02T00:00:00Z"
        assert by_oid[7]["source_time_fields"] == {"start_raw": 1609459200000, "end_raw": 1609545600000, "capture_raw": None, "encoding": "epoch_milliseconds", "declared_timezone": "UTC"}
        assert all(r["time_status"] == "observed" and r["date_precision"] == "unknown" and r["source_timezone"] == "UTC" and r["time_basis"] == "source_epoch_ms_utc_declared" for r in rows)
        reversed_audit = next(x for x in audit["records"] if x["source_objectid"] == "11")
        assert reversed_audit["exclusion_reason"] == "invalid_interval" and reversed_audit["raw_feature"]["attributes"]["extinguish_date"] == 1609372800000
        assert reversed_audit["normalized_source_end"] == "2020-12-31T00:00:00Z" and reversed_audit["canonical_evidence"] is None
        self.record("source_utc_epochs_unknown_precision_and_unswapped_reverse_interval", {"source_start": by_oid[7]["observed_start"], "source_end": by_oid[7]["observed_end"], "date_precision": "unknown"})
        assert by_oid[7]["source_properties"]["area_ha"] == by_oid[7]["source_properties"]["perim_km"] == 0
        assert set(by_oid[7]["source_properties"]) == {x[0] for x in NATIVE_FIELDS}
        self.record("all_16_properties_and_reported_zero_survive", {"reported_area_ha": 0, "reported_perim_km": 0, "native_fields": 16})
        controls = self.native("SELECT source_properties->>'objectid' AS objectid, ST_X(ST_PointN(ST_ExteriorRing((ST_Dump(geometry)[1]).geom),1)) AS x, ST_Y(ST_PointN(ST_ExteriorRing((ST_Dump(geometry)[1]).geom),1)) AS y,ST_IsValid(geometry) AS valid,ST_NPoints(geometry) AS points FROM read_parquet(" + literal(output / "hazard_extent.parquet") + ") ORDER BY objectid;")
        first = controls[0]
        assert first["objectid"] == "7" and abs(first["x"] - 153.04110502977048) <= 1e-10 and abs(first["y"] + 27.49137844673896) <= 1e-10, first
        assert all(x["valid"] and x["points"] == 5 for x in controls)
        self.record("native_geoparquet_control_proves_actual_gda94_transform", {"control": first, "tolerance_degrees": 1e-10})
        projected = self.native("SELECT ST_Distance(ST_Transform(ST_Point(" + str(first["x"]) + "," + str(first["y"]) + "),'EPSG:7844','EPSG:9473',always_xy:=true),ST_Transform(ST_Point(153.041099,-27.491391),'EPSG:7844','EPSG:9473',always_xy:=true)) AS m;")[0]["m"]
        assert abs(projected - 1.5263295259180778) < 1e-6
        self.record("projected_control_rejects_crs_relabelling", {"actual_datum_change_m": projected, "tolerance_m": 1e-6})
        bundle = read(output / "bundle.json")
        geo = bundle["tables"]["hazard_extent"]["geo"]
        assert geo["columns"]["geometry"]["crs"]["id"] == {"authority": "EPSG", "code": 7844}
        assert geo["columns"]["geometry"]["geometry_types"] == ["MultiPolygon"]
        assert all(r["source_crs"] == "EPSG:4283" for r in rows)
        native_operation = read(output / "native-operation.json")
        assert native_operation["coordinate_operation"] == OPERATION and native_operation["operation_ballpark"] is False
        assert native_operation["geometry_repair"] == native_operation["date_repair"] == "none"
        assert native_operation["grid_files_required"] == native_operation["grid_files_used"] == []
        assert native_operation["source_coordinate_accuracy_m"] is None
        manifest = self.verify(output)
        assert len(manifest["crs_operations"]) == 1 and manifest["crs_operations"][0]["source_crs"] == "EPSG:4283" and manifest["crs_operations"][0]["target_crs"] == "EPSG:7844"
        assert manifest["crs_operations"][0]["accuracy_m"] == 0.01
        self.record("typed_crs_operation_and_source_terms_close_in_verified_manifest", {"source_crs": "EPSG:4283", "canonical_crs": "EPSG:7844", "operation_accuracy_m": 0.01})
        replay, _ = self.run("replay", base)
        assert self.rows(replay) == rows and sha(replay / "hazard_extent.parquet") == sha(output / "hazard_extent.parquet")
        accepted_hash = sha(output / "hazard_extent.parquet")
        self.record("same_input_replay_identical_canonical_rows_and_parquet", {"parquet_sha256": accepted_hash})

        co = self.job("colocated", lambda s: s["features"][1].update({"geometry": copy.deepcopy(s["features"][0]["geometry"])}))
        colocated, _ = self.run("colocated", co)
        c = {r["source_properties"]["objectid"]: r for r in self.rows(colocated)}
        assert len(c) == 3 and c[7]["geometry"] == c[8]["geometry"] and c[7]["hazard_id"] != c[8]["hazard_id"]
        self.record("distinct_feature_ids_not_deduplicated_by_overlap", {"admitted": 3, "coincident_different_ids": [7, 8]})
        permuted, _ = self.run("permuted", self.job("permuted", lambda s: s["features"].reverse()))
        project = lambda rr: sorted([{k: v for k, v in r.items() if k not in {"source_release_id", "run_id"}} for r in rr], key=lambda r: r["feature_id"])
        assert project(self.rows(permuted)) == project(rows)
        self.record("input_order_preserves_semantic_rows_and_feature_identity", {"source_release_changes_with_bytes": True, "canonical_semantics_equal": True})
        captured, _ = self.run("capture-string", self.job("capture-string", lambda s: s["features"][0]["attributes"].update({"capture_date": "source supplied text, precision unknown", "capt_method": "Unknown"})))
        captured_row = next(r for r in self.rows(captured) if r["source_properties"]["objectid"] == 7)
        assert captured_row["source_time_fields"]["capture_raw"] == "source supplied text, precision unknown" and captured_row["coordinate_accuracy_m"] is None
        self.record("capture_string_and_unknown_method_do_not_fabricate_precision", {"capture_raw": captured_row["source_time_fields"]["capture_raw"], "accuracy": None})
        unknown_time, unknown_diag = self.run("missing-source-time", self.job("missing-source-time", lambda s: s["features"][0]["attributes"].update({"ignition_date": None})))
        assert len(self.rows(unknown_time)) == 2 and unknown_diag["exclusion_counts"]["unknown_interval"] == 1
        self.record("missing_source_time_excluded_without_epoch_zero", {"admitted": 2, "unknown_interval": 1})
        same_day, same_day_diag = self.run("equal-source-times", self.job("equal-source-times", lambda s: s["features"][0]["attributes"].update({"extinguish_date": 1609459200000})))
        assert len(self.rows(same_day)) == 2 and same_day_diag["exclusion_counts"]["invalid_interval"] == 2
        same_day_audit = next(r for r in read(same_day / "admission.json")["records"] if r["source_objectid"] == "7")
        assert same_day_audit["raw_feature"]["attributes"]["ignition_date"] == same_day_audit["raw_feature"]["attributes"]["extinguish_date"] == 1609459200000
        assert same_day_audit["canonical_evidence"] is None
        self.record("equal_source_dates_preserved_without_inventing_duration_or_instant", {"source_epoch_ms": 1609459200000, "admitted": 2, "invalid_interval": 2})
        outside, outside_diag = self.run("outside-product-period", self.job("outside-product-period", lambda s: s["features"][0]["attributes"].update({"ignition_date": 1767225600000, "extinguish_date": 1767312000000})))
        assert len(self.rows(outside)) == 2 and outside_diag["exclusion_counts"]["outside_product_period"] == 1
        self.record("future_dates_not_silently_admitted_as_historical_extent", {"admitted": 2, "outside_product_period": 1})
        unclosed, unclosed_diag = self.run("unclosed-ring", self.job("unclosed-ring", lambda s: s["features"][0]["geometry"]["rings"][0].pop()))
        assert len(self.rows(unclosed)) == 2 and unclosed_diag["exclusion_counts"]["invalid_geometry"] == 2
        self.record("unclosed_ring_not_silently_repaired_by_native_reader", {"invalid_geometry": 2})
        zjob = self.job("third-ordinate", lambda s: [point.append(8) for point in s["features"][0]["geometry"]["rings"][0]])
        zdir, zdiag = self.run("third-ordinate", zjob)
        assert len(self.rows(zdir)) == 2 and zdiag["exclusion_counts"]["unsupported_dimensions"] == 1
        self.record("third_ordinate_not_dropped_to_force_xy", {"unsupported_dimensions": 1})
        bad_coordinates, bad_diag = self.run("outside-operation-area", self.job("outside-operation-area", lambda s: s["features"][0].update({"geometry": {"rings": [[[10, 10], [10, 11], [11, 11], [11, 10], [10, 10]]]}})))
        assert len(self.rows(bad_coordinates)) == 2 and bad_diag["exclusion_counts"]["invalid_coordinates"] == 1
        self.record("out_of_area_coordinates_not_transformed_or_relocated", {"invalid_coordinates": 1})
        empty, empty_diag = self.run("all-missing-geometries", self.job("all-missing-geometries", lambda s: [f.update({"geometry": None}) for f in s["features"]]))
        assert self.rows(empty) == [] and empty_diag["exclusion_counts"]["missing_geometry"] == 6
        empty_manifest = self.verify(empty)
        assert empty_manifest["crs_operations"] == [] and read(empty / "native-operation.json")["execution_status"] == "not_executed_no_spatial_candidates"
        self.record("empty_canonical_output_retains_all_audit_rows_without_claiming_transform", {"raw": 6, "admitted": 0, "crs_operations_executed": 0})

        bad_sources = [
            ("duplicate-objectid", lambda s: s["features"][1]["attributes"].update({"objectid": 7}), "duplicate source objectid"),
            ("duplicate-globalid", lambda s: s["features"][1]["attributes"].update({"globalid": s["features"][0]["attributes"]["globalid"]}), "duplicate source globalid"),
            ("missing-attribute", lambda s: s["features"][0]["attributes"].pop("area_ha"), "source attribute field set changed"),
            ("extra-attribute", lambda s: s["features"][0]["attributes"].update({"invented": 0}), "source attribute field set changed"),
            ("fractional-epoch", lambda s: s["features"][0]["attributes"].update({"ignition_date": 1609459200000.5}), "must be an exact integer"),
            ("negative-area", lambda s: s["features"][0]["attributes"].update({"area_ha": -1}), "finite nonnegative"),
            ("unsupported-native-crs", lambda s: s.update({"spatialReference": {"wkid": 4326, "latestWkid": 4326}}), "must declare qualified EPSG4283"),
            ("unknown-fire-category", lambda s: s["features"][0]["attributes"].update({"fire_type": "possibly planned"}), "unqualified publisher fire type"),
            ("nonqualified-incident-id", lambda s: s["features"][0]["attributes"].update({"fire_id": "0007"}), "no qualified source incident identities"),
            ("wrong-custodian", lambda s: s["features"][0]["attributes"].update({"state": "NSW (New South Wales)"}), "differs from selected custodian state"),
            ("truncated-response", lambda s: s.update({"exceededTransferLimit": True}), "complete bounded source feature count required"),
            ("date-dictionary-drift", lambda s: next(x for x in s["fields"] if x["name"] == "capture_date").update({"type": "esriFieldTypeDate"}), "dictionary type changed"),
            ("missing-date-width", lambda s: next(x for x in s["fields"] if x["name"] == "ignition_date").pop("length"), "dictionary width changed for ignition_date"),
            ("wrong-date-width", lambda s: next(x for x in s["fields"] if x["name"] == "extinguish_date").update({"length": 4}), "dictionary width changed for extinguish_date"),
            ("duplicate-dictionary-field", lambda s: s["fields"].append(copy.deepcopy(s["fields"][0])), "dictionary field count changed"),
            ("new-response-shape", lambda s: s.update({"feature_service_scenario": "future_2100"}), "source_schema_drift"),
        ]
        for name, edit, reason in bad_sources:
            self.run(name, self.job(name, edit), error=reason)
        bad_parameters = [
            ("wrong-layer", "expected_layer_id", 0, "only qualified GA layer3"),
            ("count-mismatch", "expected_feature_count", 7, "complete bounded source feature count required"),
            ("ballpark-substitution", "operation_ballpark", True, "qualified grid-free EPSG8048"),
            ("identity-relabel", "coordinate_operation", "+proj=noop", "qualified grid-free EPSG8048"),
            ("missing-grid-substitution", "coordinate_operation", "+proj=hgridshift +grids=unavailable.tif", "qualified grid-free EPSG8048"),
            ("false-operation-accuracy", "operation_accuracy_m", 0.0, "qualified grid-free EPSG8048"),
            ("unqualified-operation-evidence", "operation_evidence", "urn:unverified", "qualified grid-free EPSG8048"),
        ]
        for name, field, value, reason in bad_parameters:
            job = copy.deepcopy(base)
            job["parameters"][field] = value
            self.run(name, job, error=reason)
        false_crs = copy.deepcopy(base)
        false_crs["assets"][0]["receipt"]["source_crs"] = "EPSG:7844"
        self.run("false-receipt-crs", false_crs, error="requires qualified GDA94")
        assert sha(output / "hazard_extent.parquet") == accepted_hash
        self.record("rejected_candidates_leave_accepted_output_unchanged", {"accepted_sha256": accepted_hash})

    def public(self, source_dir):
        source = source_dir / "qld-fnq-features-000.json"
        assert sha(source) == "bf88fa2381a38e554fec247bee5452299665cfd64cc52c3cc31fd86d27621bb2"
        original = read(source)
        job = {"operation": "disaster-import-hazard", "assets": [{"role": "fires", "path": str(source),
                "receipt": read(source_dir / "source-receipt.json"), "terms_path": str(source_dir / "terms-snapshot.json")}],
                "dependencies": [], "parameters": parameters(19)}
        output, diag = self.run("public-ga-fire-history", job)
        rows = self.rows(output)
        audit = read(output / "admission.json")
        assert len(audit["records"]) == 19 and len(rows) == 15 and diag["excluded_feature_count"] == 4
        assert [r["raw_feature"] for r in audit["records"]] == original["features"]
        excluded = {x["source_objectid"]: x["exclusion_reason"] for x in audit["records"] if not x["admitted"]}
        assert excluded == {"5829": "invalid_interval", "6468": "invalid_geometry", "6842": "invalid_geometry", "6866": "invalid_geometry"}
        assert diag["source_type_counts"] == {"bushfire": 6, "prescribed_burn": 12, "unknown": 1}
        assert diag["admitted_type_counts"] == {"bushfire": 5, "prescribed_burn": 9, "unknown": 1}
        assert all(x["identity_kind"] == "source_feature_proxy" and x["source_event_id"] is None for x in rows)
        assert all(len(x["source_properties"]) == 16 and x["source_properties"]["fire_id"] is None for x in rows)
        public_manifest = self.verify(output)
        self.record("original_public_19_features_15_admitted_4_explicit_exclusions", {"bundle": str(output / "bundle.json"), "bundle_sha256": sha(output / "bundle.json"), "manifest_sha256": sha(output / "manifest.json"), "counts": diag})
        assert next(x for x in rows if x["source_properties"]["objectid"] == 6992)["source_properties"]["area_ha"] == 0
        assert next(x for x in rows if x["source_properties"]["objectid"] == 7529)["fire_type"] == "unknown"
        assert all(x["coordinate_accuracy_m"] is None and x["date_precision"] == "unknown" for x in rows)
        native = self.native("SELECT count(*) AS n,count(*) FILTER(WHERE ST_IsValid(geometry) AND NOT ST_IsEmpty(geometry)) AS valid,sum(ST_NPoints(geometry))::BIGINT AS vertices FROM read_parquet(" + literal(output / "hazard_extent.parquet") + ");")[0]
        assert native["n"] == native["valid"] == 15 and native["vertices"] == 1012
        assert public_manifest["inputs"][0]["sha256"] == sha(source)
        self.record("public_native_output_retains_zero_unknown_type_and_unknown_precision", {"valid_geometries": native, "zero_area_oid": 6992, "unknown_type_oid": 7529})
        positive_hash = sha(output / "hazard_extent.parquet")
        for name, field, value in [
            ("public-cc0-relabel", "licence_name", "CC0"),
            ("public-false-datum", "source_crs", "EPSG:7844"),
            ("public-false-time-precision", "date_precision", "second"),
            ("public-omitted-attribution", "attribution", "Unqualified unrestricted data"),
            ("public-false-source-id", "source_id", "GA_CURRENT_LIVE_FIRE"),
            ("public-false-reference-period", "reference_period", "Current hazard today"),
        ]:
            bad = copy.deepcopy(job)
            bad["assets"][0]["receipt"][field] = value
            self.run(name, bad, error="qualified public receipt requires canonical")
        synthetic_spoof = copy.deepcopy(job)
        synthetic_spoof["assets"][0]["receipt"] = receipt(source)
        synthetic_spoof["assets"][0].pop("terms_path")
        self.run("public-bytes-falsely-synthetic", synthetic_spoof, error="qualified public bytes cannot be relabelled synthetic")
        bad_terms = copy.deepcopy(job)
        replacement_terms = self.output / "sources" / "public-unqualified-terms.txt"
        replacement_terms.write_text("Synthetic substituted rights text: not GA permission.\n")
        bad_terms["assets"][0]["terms_path"] = str(replacement_terms)
        bad_terms["assets"][0]["receipt"]["terms_sha256"] = sha(replacement_terms)
        self.run("public-substituted-terms", bad_terms, error="qualified public receipt requires canonical")
        assert sha(output / "hazard_extent.parquet") == positive_hash
        self.record("public_accepted_artifact_survives_rights_and_metadata_rejections", {"parquet_sha256": positive_hash})


def main():
    global ROOT
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--project-root", type=Path, default=ROOT)
    parser.add_argument("--public-source-dir", type=Path)
    args = parser.parse_args()
    ROOT = args.project_root.resolve()
    q = Qualification(args.binary, args.runtime, args.output)
    q.synthetic()
    if args.public_source_dir:
        q.public(args.public_source_dir.resolve())
    receipt_data = {"status": "passed", "binary_sha256": sha(q.binary), "driver_sha256": sha(Path(__file__)),
                    "checks_passed": len(q.cases), "cases": q.cases, "public_source_checked": args.public_source_dir is not None}
    save(q.output / "qualification.json", receipt_data)
    print(json.dumps({"status": "passed", "checks_passed": len(q.cases), "qualification": str(q.output / "qualification.json")}))


if __name__ == "__main__":
    main()
