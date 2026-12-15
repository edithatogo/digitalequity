#!/usr/bin/env python3
"""Native offline Track06 import/panel qualification on tiny authored assets.

No acquisition, compiler or statistical estimator is invoked here. Optional
real-source qualification consumes an explicitly supplied immutable local job.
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
import struct
import subprocess
import time
import zipfile
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
HEADER = ["Code", "DataSource", "Name", "Worksheet", "Year", "StateTerritory",
    "GeographicUnit", "GeographicCode", "GeographicAreaName", "GeographicGroup",
    "DemographicGroup", "PPHGroup", "PPHCondition", "MeasureName", "MeasureValue", "Flag", "FlagExplanation"]
CSV_MEMBER = "aihw-hpf-76-csv-file-2017-18-to-2023-24.csv"
METADATA_MEMBER = "aihw-hpf-76-2017-18-to-2023-24-metadata.xlsx"
README_MEMBER = "aihw-hpf-76-2017-18-to-2023-24-readme.txt"
COUNT = "Number of hospitalisations"
CRUDE = "Hospitalisations per 100,000 people (crude)"
STANDARDISED = "Hospitalisations per 100,000 people (age-standardised)"
ERP = "Estimated resident population"


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def read(path):
    return json.loads(Path(path).read_text())


def reference(path):
    return {"path": str(Path(path).resolve()), "sha256": sha(path)}


def typed_bytes(value):
    def encode(v):
        if v is None: return b"n"
        if v is True: return b"t"
        if v is False: return b"f"
        if isinstance(v, str):
            raw = v.encode(); return b"s" + str(len(raw)).encode() + b":" + raw
        if isinstance(v, int): return b"i" + str(v).encode() + b";"
        if isinstance(v, float):
            assert math.isfinite(v)
            return b"d" + struct.pack(">d", v).hex().encode() + b";"
        if isinstance(v, list): return b"a" + str(len(v)).encode() + b"[" + b"".join(map(encode, v)) + b"]"
        if isinstance(v, dict): return b"o" + str(len(v)).encode() + b"{" + b"".join(encode(k) + encode(v[k]) for k in sorted(v)) + b"}"
        raise TypeError(type(v))
    return b"dhe-typed-json-f64-v1\n" + encode(value)


def scope_id(definition):
    normalized = copy.deepcopy(definition)
    normalized["members"].sort(key=typed_bytes)
    return "outcomes-scope:" + hashlib.sha256(typed_bytes(normalized)).hexdigest()


def polygon(x, y=-17.0, width=0.01):
    ring = [(x, y), (x + width, y), (x + width, y + width), (x, y + width), (x, y)]
    return (struct.pack("<BII", 1, 6, 1) + struct.pack("<BIII", 1, 3, 1, len(ring))
            + b"".join(struct.pack("<dd", *p) for p in ring)).hex()


def receipt(path, family, geography="SA3:ASGS2021", crs=None):
    digest = sha(path)
    return {"schema_version": "0.1.0", "source_release_id": "synthetic_" + family + "_" + digest[:16],
        "source_id": "SYNTHETIC_OUTCOMES_" + family.upper(), "publisher": "Project-authored synthetic qualification fixture",
        "landing_url": "urn:dhe:synthetic:outcomes:" + family, "asset_uri": str(Path(path).resolve()),
        "release_label": "Explicitly synthetic input; no observed hospital or mobile network evidence",
        "retrieved_at": "2026-12-15T00:00:00Z", "published_at": None,
        "observed_start": "2017-07-01T00:00:00Z", "observed_end": "2021-07-01T00:00:00Z",
        "reference_period": "Synthetic four financial years", "period_type": "multi_year", "date_precision": "year",
        "sha256": digest, "source_crs": crs, "native_geography": geography,
        "native_resolution": "Authored tiny native-support fixture; not real-world precision",
        "licence_name": "Project-authored synthetic test data", "licence_url": None, "terms_sha256": digest,
        "attribution": "Digital Health Equity synthetic qualification; no empirical evidence",
        "receipt_status": "verified_asset", "analysis_eligibility": "eligible",
        "analysis_eligibility_reason": "Synthetic native acceptance only", "access_status": "synthetic",
        "reuse_status": "permitted", "redistribution_status": "permitted",
        "evidence_url": "urn:dhe:synthetic:outcomes:" + family, "limitations": "Synthetic fixture only."}


def source_rows():
    rows = []
    for code, values in {"90001": [80, 90, 95, 102], "90002": [60, 70, 80, 83], "90003": [100, 110, 120, 130]}.items():
        for t, count in enumerate(values):
            for measure, value in [(COUNT, count), (CRUDE, count * 100), (STANDARDISED, count * 80 + 3), (ERP, 1000)]:
                rows.append(dict(zip(HEADER, ["PPH", "National Hospital Morbidity Database (NHMD)",
                    "Potentially preventable hospitalisations by small geographic areas 2017-18 to 2023-24",
                    "Table4", f"{2017+t}–{str(2018+t)[-2:]}", "Qld", "SA3", code,
                    "Synthetic unit " + code, "Synthetic remoteness stratum", "All persons", "Total PPH", "Total PPH",
                    measure, str(value), "", ""])))
    return rows


def source_zip(path, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=HEADER, lineterminator="\r\n")
    writer.writeheader(); writer.writerows(rows)
    metadata = io.BytesIO()
    values = HEADER + ["SA3 = Statistical Area Level 3 (ABS ASGS Edition 3)", "n.p. = Not published", ".. = Not applicable"]
    sheet = '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
    sheet += "".join(f'<row r="{i}"><c r="A{i}" t="inlineStr"><is><t>{escape(v)}</t></is></c></row>' for i, v in enumerate(values, 1))
    sheet += "</sheetData></worksheet>"
    with zipfile.ZipFile(metadata, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(CSV_MEMBER, stream.getvalue().encode("cp1252"))
        z.writestr(METADATA_MEMBER, metadata.getvalue())
        z.writestr(README_MEMBER, "Synthetic source-format fixture referencing National Hospital Morbidity Database fields; not empirical data.")


def support_bundle(directory, variant="operational"):
    template = read(ROOT / "fixtures/contracts/minimal.json")
    raw = directory / "support-original.json"
    areas = []
    for i, code in enumerate(["90001", "90002", "90003"]):
        row = copy.deepcopy(template["tables"]["area"]["rows"][0])
        row.update(area_type="SA3", area_code=code, area_name="Synthetic unit " + code,
                   geography_version="ASGS2021", valid_from="2021-07-01", valid_to="2026-07-01",
                   geometry=polygon(145.0 + i * 0.02), boundary_version="synthetic-2021-v1")
        if variant == "nonspatial_area" and code == "90003":
            row.update(is_spatial=False, geometry=None)
        areas.append(row)
    interventions = []
    for i, date in enumerate(["2019-07-01", "2020-07-01"]):
        row = copy.deepcopy(template["tables"]["intervention"]["rows"][0])
        row.update(intervention_id="synthetic-event-" + str(i), operator_id="SYNTHETIC-MNO", status="Complete",
                   award_date="2017-01-01", service_start_date=date, date_precision="day",
                   funded_site_id="synthetic-funded-" + str(i),
                   geometry=struct.pack("<BIdd", 1, 1, 145.005 + i * 0.02, -16.995).hex())
        if variant == "funded_only" and i == 0:
            row["service_start_date"] = None
        if variant == "unlocated_event" and i == 0:
            row["geometry"] = None
        if variant == "uncertain_cross_boundary" and i == 0:
            row["service_start_date"] = None
            row["date_intervals"] = [{"event": "service_start", "start": "2019-06-01", "end": "2019-08-01", "date_precision": "month"}]
            row["date_precision"] = "month"
        interventions.append(row)
    if variant == "later_uncertain_event":
        later = copy.deepcopy(interventions[0])
        later.update(intervention_id="synthetic-event-later", funded_site_id="synthetic-funded-later",
            service_start_date=None, date_precision="month",
            date_intervals=[{"event":"service_start","start":"2020-06-01","end":"2020-08-01","date_precision":"month"}],
            geometry=struct.pack("<BIdd",1,1,145.007,-16.994).hex())
        interventions.append(later)
    domain = copy.deepcopy(template["tables"]["coverage_domain"]["rows"][0])
    domain.update(operator_id="SYNTHETIC-MNO", footprint_id="SYNTHETIC-FOOTPRINT", coverage_domain_id="SYNTHETIC-DOMAIN",
                  observed_start="2017-07-01T00:00:00Z", observed_end="2021-07-01T00:00:00Z", geometry=polygon(145.0, width=0.06))
    coverage = copy.deepcopy(template["tables"]["coverage_prediction"]["rows"][0])
    coverage.update(operator_id="SYNTHETIC-MNO", host_network_id="SYNTHETIC-MNO", footprint_id="SYNTHETIC-FOOTPRINT",
        coverage_domain_id="SYNTHETIC-DOMAIN", coverage_feature_id="SYNTHETIC-COVERAGE", coverage_regime="carrier_legacy",
        original_label="Synthetic predicted coverage", standard_tier=None, map_reference_date="2017-07-01",
        publication_date="2017-07-01", geometry=domain["geometry"])
    tables = {"area": {"rows": areas, "geo": template["tables"]["area"]["geo"]},
        "intervention": {"rows": interventions, "geo": template["tables"]["intervention"]["geo"]},
        "coverage_prediction": {"rows": [coverage], "geo": template["tables"]["coverage_prediction"]["geo"]},
        "coverage_domain": {"rows": [domain], "geo": template["tables"]["coverage_domain"]["geo"]}}
    save(raw, {"synthetic": True, "original_native_rows": tables})
    source = receipt(raw, "support", crs="EPSG:7844")
    for table in tables.values():
        for row in table["rows"]: row["source_release_id"] = source["source_release_id"]; row["run_id"] = None
    tables["source_release"] = {"rows": [source]}
    bundle = directory / "support-bundle.json"
    save(bundle, {"schema_version": "0.1.0", "bundle_kind": "canonical", "tables": tables})
    return bundle, source


def import_job(directory, rows=None, support_variant="operational"):
    directory.mkdir(parents=True)
    archive = directory / "source.zip"
    source_zip(archive, source_rows() if rows is None else rows)
    support, support_receipt = support_bundle(directory, support_variant)
    source = receipt(archive, "outcomes")
    return {"operation": "outcomes-import", "assets": [{"role": "outcomes_original", "path": str(archive), "receipt": source}],
        "parameters": {"adapter": "aihw_hpf76_sa3_v1", "area_codes": ["90001", "90002", "90003"],
            "subgroups": ["All persons"], "measure_types": ["count", "crude_rate", "direct_standardised_rate"], "max_selected_rows": 100},
        "dependencies": [reference(support)]}, support_receipt


def panel_job(directory, imported, support_source, complete=True, wrong_inventory=False):
    source = next(s for s in read(imported / "bundle.json")["tables"]["source_release"]["rows"] if s["source_id"].startswith("SYNTHETIC_OUTCOMES_OUTCOMES"))
    member = {"source_release_id": support_source["source_release_id"], "operator_id": "SYNTHETIC-MNO", "host_network_id": "SYNTHETIC-MNO",
              "footprint_id": "SYNTHETIC-FOOTPRINT", "technology": "4G", "service_type": "mobile"}
    scope = {"scope_version": "synthetic-scope-v1", "scope_status": "identified_members", "aggregation_rule": "single_member",
             "retail_wholesale_eligibility": "retail", "members": [member]}
    identity = scope_id(scope)
    definition = {"exposure_definition_version": "synthetic-commissioning-v1", "treatment_kind": "commissioning", "intensity_unit": "sites",
                  "intensity_minimum": 0, "intensity_maximum": 1, "study_start": "2017-07-01T00:00:00Z", "study_end": "2021-07-01T00:00:00Z"}
    job = {"operation": "outcomes-panel", "assets": [], "dependencies": [reference(imported / "bundle.json")], "parameters": {
        "outcome_selector": {"source_release_id": source["source_release_id"], "outcome_id": "potentially_preventable_hospitalisations",
            "outcome_definition_version": "aihw_nhapi18_2024_nhmd_hpf76_v1", "measure_type": "count", "subgroup_id": "all_persons"},
        "exposure_definition_version": definition["exposure_definition_version"], "network_scope_id": identity,
        "outcomes_contracts": {"version": "0.1.0", "network_scopes": [{"network_scope_id": identity, "definition": scope}],
            "exposure_definitions": [definition], "designs": []}}}
    if complete:
        path = directory / ("treatment-inventory-" + sha(imported / "bundle.json")[:16] + ("-wrong" if wrong_inventory else "") + ".json")
        inventory = {"schema_version": "synthetic_event_inventory_v1", "area_type": "SA3", "geography_version": "ASGS2021",
            "study_start": definition["study_start"], "study_end": definition["study_end"], "coverage_regime": "carrier_legacy",
            "network_scope_id": identity, "units": [{"area_code": code, "intervention_ids": ([] if i == 2 else ["synthetic-event-" + str(i)]),
                "inventory_status": "complete"} for i, code in enumerate(["90001", "90002", "90003"])]}
        if wrong_inventory: inventory["units"][0]["intervention_ids"] = []
        save(path, inventory)
        job["assets"].append({"role": "treatment_inventory", "path": str(path), "receipt": receipt(path, "inventory")})
    return job


def public_panel_job(imported):
    """A real import with unresolved exposure remains a valid public panel."""
    source = next(s for s in read(imported / "bundle.json")["tables"]["source_release"]["rows"]
                  if s["source_id"] == "AIHW_PPH_2017_2024")
    scope = {"scope_version": "public-unassessed-v1", "scope_status": "not_assessed",
             "aggregation_rule": "not_assessed", "retail_wholesale_eligibility": "unknown", "members": []}
    identity = scope_id(scope)
    definition = {"exposure_definition_version": "public-commissioning-unresolved-v1", "treatment_kind": "commissioning",
                  "intensity_unit": "sites", "intensity_minimum": 0, "intensity_maximum": None,
                  "study_start": source["observed_start"], "study_end": source["observed_end"]}
    return {"operation": "outcomes-panel", "assets": [], "dependencies": [reference(imported / "bundle.json")],
            "parameters": {"outcome_selector": {"source_release_id": source["source_release_id"],
                "outcome_id": "potentially_preventable_hospitalisations",
                "outcome_definition_version": "aihw_nhapi18_2024_nhmd_hpf76_v1",
                "measure_type": "direct_standardised_rate", "subgroup_id": "all_persons"},
                "exposure_definition_version": definition["exposure_definition_version"], "network_scope_id": identity,
                "outcomes_contracts": {"version": "0.1.0", "network_scopes": [{"network_scope_id": identity, "definition": scope}],
                    "exposure_definitions": [definition], "designs": []}}}


def authored_public_bypass(directory, imported):
    """Keep genuine ZIP/terms hashes but replace one caller-authored outcome.

    This constructs no manifest or run. It exercises the generic source-only
    canonical admission boundary with actual public source bytes unchanged.
    """
    original = read(imported / "bundle.json")
    bundle = {"schema_version": original["schema_version"], "bundle_kind": "canonical",
              "tables": {name: copy.deepcopy(original["tables"][name])
                         for name in ["source_release", "area", "outcome_panel"]}}
    files = {r["source_release_id"]: r for r in read(imported / "input-receipts.json") if "source_release_id" in r}
    assets = []
    for index, source in enumerate(bundle["tables"]["source_release"]["rows"]):
        original_file = files[source["source_release_id"]]
        source["asset_uri"] = original_file["asset"]
        assets.append({"role": f"verified_public_asset_{index}", "path": original_file["asset"],
                       "terms_path": original_file["terms"], "receipt": copy.deepcopy(source)})
        assert sha(original_file["asset"]) == source["sha256"]
        assert sha(original_file["terms"]) == source["terms_sha256"]
    for table in bundle["tables"].values():
        for row in table["rows"]:
            if "run_id" in row: row["run_id"] = None
    changed = next(row for row in bundle["tables"]["outcome_panel"]["rows"]
                   if row["area_code"] == "30601" and row["period_start"] == "2017-07-01T00:00:00Z"
                   and row["measure_type"] == "direct_standardised_rate")
    assert changed["value"] == 3170
    changed["value"] = 999999
    path = directory / "caller-authored-public-rows.json"
    save(path, bundle)
    job = public_panel_job(imported)
    job.update(assets=assets, dependencies=[reference(path)])
    return job


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--public-job", type=Path)
    parser.add_argument("--public-panel-job", type=Path)
    args = parser.parse_args()
    args.binary = args.binary.resolve(); args.runtime = args.runtime.resolve(); args.work = args.work.resolve()
    args.work.mkdir(parents=True, exist_ok=False)
    (args.work / "jobs").mkdir(); (args.work / "outputs").mkdir()
    results = []

    def run(name, job, accept=True, reason=None):
        path = args.work / "jobs" / (name + ".json"); save(path, job)
        output = args.work / "outputs" / name
        operation = "import" if job["operation"] == "outcomes-import" else "panel"
        command = [str(args.binary), "--runtime", str(args.runtime), "--offline", "outcomes", operation,
                   "--manifest", str(path), "--output", str(output)]
        started = time.monotonic()
        proc = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=300)
        (args.work / "jobs" / (name + ".stdout")).write_text(proc.stdout)
        (args.work / "jobs" / (name + ".stderr")).write_text(proc.stderr)
        assert (proc.returncode == 0) == accept, (name, proc.returncode, proc.stdout, proc.stderr)
        if not accept and reason: assert reason in proc.stderr, (name, proc.stderr)
        if accept:
            verify = subprocess.run([str(args.binary), "--runtime", str(args.runtime), "--offline", "manifest", "verify",
                "--input", str(output / "manifest.json")], cwd=ROOT, text=True, capture_output=True, timeout=300)
            assert verify.returncode == 0, (name, verify.stderr)
            manifest = read(output / "manifest.json")
            for artifact in manifest["outputs"]:
                file = output / artifact["path"]
                with file.open("rb") as stream:
                    assert stream.read(4) == b"PAR1"; stream.seek(-4, 2); assert stream.read() == b"PAR1"
                assert sha(file) == artifact["sha256"]
        results.append({"case": name, "expected": "accept" if accept else "reject", "status": "passed",
                        "elapsed_seconds": time.monotonic() - started, "command": command})
        print(name + ": passed", flush=True)
        return output

    job, support = import_job(args.work / "source-base")
    baseline = run("baseline", job)
    repeated = run("baseline_repeat", job)
    first_manifest, repeated_manifest = read(baseline / "manifest.json"), read(repeated / "manifest.json")
    assert first_manifest["run_id"] == repeated_manifest["run_id"]
    assert [(r["table"], r["sha256"]) for r in first_manifest["outputs"]] == [(r["table"], r["sha256"]) for r in repeated_manifest["outputs"]]
    rows = read(baseline / "bundle.json")["tables"]["outcome_panel"]["rows"]
    assert len(rows) == 36
    first = next(r for r in rows if r["area_code"] == "90001" and r["source_period_label"] == "2017–18" and r["measure_type"] == "direct_standardised_rate")
    assert first["value"] == 6403 and first["denominator"] == 1000 and first["variance"] is None
    assert first["period_start"] == "2017-07-01T00:00:00Z" and first["period_end"] == "2018-07-01T00:00:00Z"
    assert first["source_record"]["rate_recomputed"] is False
    for name, edit, reason in [
        ("blank_without_flag", lambda r: r[0].update(MeasureValue=""), "blank AIHW numeric"),
        ("negative_count", lambda r: r[0].update(MeasureValue="-1"), "negative/nonfinite"),
        ("fractional_count", lambda r: r[0].update(MeasureValue="1.5"), "must be integral"),
        ("bad_period", lambda r: r[0].update(Year="2017–19"), "financial-year label"),
        ("bad_flag", lambda r: r[0].update(Flag="n.p.", FlagExplanation="Not published"), "suppressed AIHW value must be absent"),
        ("duplicate_measure", lambda r: r.append(copy.deepcopy(r[0])), "duplicate native outcome"),
        ("changed_geography", lambda r: r[0].update(GeographicAreaName="Incorrect native area"), "publisher area name"),
    ]:
        raw = source_rows(); edit(raw)
        mutation, _ = import_job(args.work / ("source-" + name), raw)
        run(name, mutation, False, reason)
    raw = source_rows(); raw[0].update(MeasureValue="", Flag="n.p.", FlagExplanation="Not published")
    suppressed, _ = import_job(args.work / "source-suppressed", raw)
    output = run("suppressed_numerator_visible_rate", suppressed)
    rates = read(output / "bundle.json")["tables"]["outcome_panel"]["rows"]
    selected = next(r for r in rates if r["area_code"] == "90001" and r["period_start"] == "2017-07-01T00:00:00Z" and r["measure_type"] == "crude_rate")
    assert selected["value"] == 8000 and selected["numerator"] is None and selected["numerator_status"] == "suppressed" and selected["suppression_reason"]
    known = run("known_complete_inventory", panel_job(args.work, baseline, support))
    panels = read(known / "bundle.json")["tables"]
    assert len(panels["outcome_panel"]["rows"]) == len(panels["exposure_panel"]["rows"]) == 12
    states = {code: [r["treatment_status"] for r in panels["exposure_panel"]["rows"] if r["area_code"] == code] for code in ["90001", "90002", "90003"]}
    assert states["90001"] == ["not_yet_treated", "not_yet_treated", "treated", "treated"]
    assert states["90002"] == ["not_yet_treated", "not_yet_treated", "not_yet_treated", "treated"]
    assert states["90003"] == ["study_never_treated"] * 4
    unknown_role = panel_job(args.work, baseline, support)
    unknown_role["assets"][0]["role"] = "unqualified_support"
    run("unknown_panel_asset_role", unknown_role, False, "only synthetic treatment_inventory assets")
    missing_geometry_job, missing_geometry_support = import_job(args.work / "source-nonspatial-area", support_variant="nonspatial_area")
    missing_geometry_import = run("nonspatial_area_import", missing_geometry_job)
    run("nonspatial_area_cannot_be_control", panel_job(args.work, missing_geometry_import, missing_geometry_support),
        False, "selected panel areas require native polygons")
    missing = run("missing_inventory", panel_job(args.work, baseline, support, complete=False))
    assert all(r["treatment_status"] == "unknown" and r["intensity"] is None and r["comparison_eligible"] is None
               for r in read(missing / "bundle.json")["tables"]["exposure_panel"]["rows"])
    run("false_absence_rejected", panel_job(args.work, baseline, support, wrong_inventory=True), False, "inventory event identities differ")
    def inventory_change(job, name, edit):
        asset = job["assets"][0]
        changed = read(asset["path"]); edit(changed)
        path = args.work / ("inventory-" + name + ".json"); save(path, changed)
        asset.update(path=str(path), receipt=receipt(path,"inventory-"+name))
        return job
    regime = inventory_change(panel_job(args.work,baseline,support), "wrong-regime", lambda inv:inv.update(coverage_regime="acma_2026"))
    run("regime_substitution_rejected",regime,False,"inventory coverage regime differs")
    null_job, null_support = import_job(args.work / "source-unlocated",support_variant="unlocated_event")
    null_imported = run("unlocated_import",null_job)
    null_panel_job = inventory_change(panel_job(args.work,null_imported,null_support),"unlocated",lambda inv:inv["units"][0].update(intervention_ids=[]))
    null_panel = run("unlocated_event_remains_unknown",null_panel_job)
    assert all(r["treatment_status"]=="unknown" and r["comparison_eligible"] is None and r["intensity"] is None
        for r in read(null_panel / "bundle.json")["tables"]["exposure_panel"]["rows"])
    interval_job, interval_support = import_job(args.work / "source-later-interval",support_variant="later_uncertain_event")
    interval_imported = run("later_interval_import",interval_job)
    interval_panel_job = inventory_change(panel_job(args.work,interval_imported,interval_support),"later-interval",
        lambda inv:inv["units"][0]["intervention_ids"].append("synthetic-event-later"))
    interval_panel_job["parameters"]["outcomes_contracts"]["exposure_definitions"][0]["intensity_maximum"]=2
    interval_panel = run("later_interval_count_is_bounded",interval_panel_job)
    exposed = next(r for r in read(interval_panel / "bundle.json")["tables"]["exposure_panel"]["rows"]
        if r["area_code"]=="90001" and r["period_start"]=="2019-07-01T00:00:00Z")
    assert exposed["treatment_status"]=="treated" and exposed["intensity"] is None and exposed["intensity_status"]=="unknown"
    assert exposed["intensity_lower"]==1 and exposed["intensity_upper"]==2 and exposed["uncertainty_type"]=="operational_date_interval"
    for variant in ["funded_only", "uncertain_cross_boundary"]:
        variant_job, variant_support = import_job(args.work / ("source-" + variant), support_variant=variant)
        imported = run(variant + "_import", variant_job)
        panel = run(variant + "_panel", panel_job(args.work, imported, variant_support))
        exposures = read(panel / "bundle.json")["tables"]["exposure_panel"]["rows"]
        assert all(r["treatment_status"] == "unknown" for r in exposures if r["area_code"] == "90001")
    if args.public_job:
        public = run("public_source", read(args.public_job))
        real = read(public / "bundle.json")["tables"]["outcome_panel"]["rows"]
        assert len(real) == 42 and {r["area_code"] for r in real} == {"30601", "30602"}
        assert all(r["source_record"]["synthetic"] is False for r in real)
        # A genuine source ZIP does not admit altered or unreviewed terms.
        terms_job = read(args.public_job)
        terms_asset = next(asset for asset in terms_job["assets"] if asset["role"] == "outcomes_original")
        terms_path = Path(terms_asset["terms_path"])
        if not terms_path.is_absolute(): terms_path = args.public_job.resolve().parent / terms_path
        changed_terms = args.work / "unreviewed-copyright-snapshot.html"
        changed_terms.write_bytes(terms_path.read_bytes() + b"\n<!-- Authored mutation for rejection qualification; not publisher content. -->\n")
        terms_asset["terms_path"] = str(changed_terms)
        run("altered_public_terms_bytes", terms_job, False, "source terms checksum mismatch")
        terms_asset["receipt"]["terms_sha256"] = sha(changed_terms)
        run("unreviewed_public_terms_snapshot", terms_job, False, "unqualified AIHW release or terms bytes")
        genuine_job = public_panel_job(public)
        if args.public_panel_job:
            genuine_job = read(args.public_panel_job)
            replaced = 0
            for index, dependency in enumerate(genuine_job["dependencies"]):
                producer = Path(dependency["path"]).parent / "manifest.json"
                if producer.is_file() and read(producer)["command"] == "dhe run outcomes-import --offline":
                    genuine_job["dependencies"][index] = reference(public / "bundle.json")
                    replaced += 1
            assert replaced == 1, "Public panel job must select one actual outcome import"
        real_panel = run("public_qualified_panel", genuine_job)
        actual = read(real_panel / "bundle.json")["tables"]
        assert len(actual["outcome_panel"]["rows"]) == len(actual["exposure_panel"]["rows"]) == 14
        assert all(row["treatment_status"] == "unknown" and row["comparison_eligible"] is None
                   for row in actual["exposure_panel"]["rows"])
        provenance = read(real_panel / "comparability.json")["outcome_provenance"]
        assert provenance["admission"] == "qualified_outcomes_import"
        assert provenance["bundle_sha256"] == sha(public / "bundle.json")
        bypass = authored_public_bypass(args.work, public)
        run("authored_public_outcomes_rejected", bypass, False, "only synthetic treatment_inventory assets")
        wrong_producer = copy.deepcopy(genuine_job)
        wrong_producer["dependencies"] = [reference(real_panel / "bundle.json")]
        run("public_panel_is_not_import_producer", wrong_producer, False, "verified direct outcomes-import producer")
    save(args.work / "qualification.json", {"status": "passed", "binary_sha256": sha(args.binary),
        "runtime_sha256": sha(args.runtime), "cases": results, "counts": {"passed": len(results)}})
    print(json.dumps({"status": "passed", "cases": len(results), "receipt": str(args.work / "qualification.json")}))


if __name__ == "__main__":
    main()
