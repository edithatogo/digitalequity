#!/usr/bin/env python3
"""Focused actual-CLI qualification of Track 02 access aggregation.

Inputs are project-authored canonical sources with independent fixed durations,
populations and coverage tiers. DuckDB Spatial constructs/joins geometry. This
qualifies the access engine, not the accuracy of synthetic routes or a new OSRM
profile. Source acquisition and public clinical claims are outside this driver.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PERIOD = "2021-08-10"
PROFILE = "b" * 64
GRAPH = "synthetic-care-graph"


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def close(actual, expected, tolerance=1e-8):
    assert actual is not None and abs(actual - expected) <= tolerance, (actual, expected)


def scientific_settings(parameters):
    """Independent authoring of the explicitly agreed protocol field list."""
    p = copy.deepcopy(parameters)
    p.pop("protocol", None)
    p.pop("origin_run_id", None)
    p.setdefault("opening_hours_policy", "reported_status")
    for key in ["freshness_max_days", "coverage_selection", "target_area_type",
                "target_geography_version", "crosswalk_weight_basis",
                "crosswalk_reference_period", "context"]:
        p.setdefault(key, None)
    p["facility_versions"].sort(key=lambda f: (f["facility_id"], f["facility_version"]))
    if p["context"] is not None:
        c = p["context"]
        c.setdefault("workforce_reference_period", None)
        c.setdefault("service_use_reference_period", None)
        c.setdefault("covariates", [])
        c.setdefault("classifications", [])
        c["covariates"].sort(key=lambda x: (x["variable_id"], x["reference_period"], x["definition_version"], x["stratum_id"]))
        c["classifications"].sort(key=lambda x: (x["classification_id"], x["classification_version"]))
    return p


class Qualification:
    def __init__(self, binary, runtime, work):
        self.work = work.resolve()
        self.work.mkdir(parents=True, exist_ok=False)
        (self.work / "sources").mkdir()
        (self.work / "jobs").mkdir()
        self.binary = self.work / "dhe-under-test"
        shutil.copy2(binary.resolve(), self.binary)
        self.runtime = runtime.resolve()
        self.config = read(self.runtime)
        self.base = read(ROOT / "fixtures/contracts/minimal.json")
        self.care = read(ROOT / "fixtures/care/minimal.json")
        self.results = []
        self.terms = self.work / "sources/terms.txt"
        self.terms.write_text("Project-authored synthetic qualification data, dedicated under CC0-1.0. No real patients, measurements or facilities.\n")

    def record(self, name, details):
        value = {"case": name, "status": "passed", "details": details}
        self.results.append(value)
        print(json.dumps(value), flush=True)

    def native(self, sql):
        prefix = "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET threads=1; LOAD " + literal(self.config["spatial"]["path"]) + "; "
        p = subprocess.run([self.config["tools"]["duckdb"]["path"], "-no-init", "-json", ":memory:", "-c", prefix + sql], text=True, capture_output=True)
        assert p.returncode == 0, p.stderr
        return json.loads(p.stdout or "[]")

    def geometry(self, wkt, multi=False):
        expression = "ST_Transform(ST_GeomFromText(" + literal(wkt) + "),'EPSG:9473','EPSG:7844',always_xy:=true)"
        if multi:
            expression = "ST_Multi(" + expression + ")"
        return self.native("SELECT lower(ST_AsHEXWKB(" + expression + ")) g;")[0]["g"]

    def rectangle(self, left, right):
        x0, x1, y0, y1 = 1000000 + left, 1000000 + right, -3000000, -2999500
        return self.geometry(f"POLYGON(({x0} {y0},{x1} {y0},{x1} {y1},{x0} {y1},{x0} {y0}))", True)

    def source(self, name, payload, role="table"):
        path = self.work / "sources" / (name + ".json")
        save(path, payload)
        receipt = copy.deepcopy(read(ROOT / "fixtures/foundation/runtime/job.json")["assets"][0]["receipt"])
        receipt.update(source_release_id=name, source_id=name, asset_uri=str(path), sha256=sha(path),
                       terms_sha256=sha(self.terms), observed_start="2026-01-01T00:00:00Z", observed_end="2027-01-01T00:00:00Z",
                       reference_period="synthetic-reference", period_type="interval", date_precision="day", source_crs="EPSG:7844",
                       licence_name="CC0 1.0 Universal", licence_url="https://creativecommons.org/publicdomain/zero/1.0/",
                       limitations="Project-authored synthetic inputs with independent known counts and durations; no observed route accuracy, real patient or clinical-service claim.")
        return {"role": role, "path": str(path), "terms_path": str(self.terms), "receipt": receipt}

    def run(self, name, job, error=None):
        path = self.work / "jobs" / (name + ".json")
        save(path, job)
        output = self.work / name
        p = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", "run", "--job", str(path), "--output", str(output)], cwd=ROOT, text=True, capture_output=True)
        path.with_suffix(".stdout").write_text(p.stdout)
        path.with_suffix(".stderr").write_text(p.stderr)
        if error:
            assert p.returncode != 0 and error in p.stderr, (name, p.returncode, p.stderr)
            assert not output.exists(), "Rejected candidate must not publish an output"
            self.record(name, {"expected_rejection": error, "no_partial_output": True})
            return None
        assert p.returncode == 0, (name, p.stderr)
        result = json.loads(p.stdout)
        assert result["status"] == "passed", result
        return output, result["diagnostics"]

    def canonical(self, name, table, rows, dependencies=()):
        asset = self.source(name, rows)
        output, _ = self.run(name + "-canonical", {"operation": "canonical-table", "assets": [asset], "parameters": {"table": table}, "dependencies": list(dependencies)})
        return {"path": str(output / "bundle.json"), "sha256": sha(output / "bundle.json")}

    def verify(self, output):
        p = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify", "--input", str(output / "manifest.json")], cwd=ROOT, text=True, capture_output=True)
        assert p.returncode == 0, p.stderr
        manifest = read(output / "manifest.json")
        item = next(v for v in manifest["outputs"] if v["table"] == "care_access")
        assert sha(output / item["path"]) == item["sha256"]
        assert manifest["environment"]["operating_system"] == "Linux"
        assert isinstance(manifest["parameters"]["build_source_dirty"], bool)
        physical = self.native("SELECT type FROM parquet_schema(" + literal(output / item["path"]) + ") WHERE name='geometry';")
        assert physical == [{"type": "BYTE_ARRAY"}], physical
        meta = self.native("SELECT decode(value) v FROM parquet_kv_metadata(" + literal(output / item["path"]) + ") WHERE decode(key)='geo';")
        assert json.loads(meta[0]["v"])["columns"]["geometry"]["crs"]["id"] == {"authority": "EPSG", "code": 7844}
        return item["content_sha256"]

    def access_rows(self, output):
        return read(output / "bundle.json")["tables"]["care_access"]["rows"]

    def one(self, output):
        row, = self.access_rows(output)
        return row

    def make_coverage(self, name="synthetic-care-coverage", variant=None, domain_geometry=None):
        domain = copy.deepcopy(self.base["tables"]["coverage_domain"]["rows"][0])
        domain.update(source_release_id=name, run_id=None, coverage_domain_id=name + "-domain", operator_id="MNO-A", technology="4G", footprint_id="A-RETAIL", is_exhaustive=True,
                      domain_basis="Author-declared synthetic domain; absent tiers still remain unknown", geometry=domain_geometry or self.region)
        rows = []
        for i, tier in enumerate(["good", "basic", "no_coverage"]):
            row = copy.deepcopy(self.base["tables"]["coverage_prediction"]["rows"][0])
            row.update(source_release_id=name, run_id=None, coverage_feature_id=f"{name}-{i}", operator_id="MNO-A", host_network_id="HOST-A", brand_id=None,
                       network_sharing_group=None, footprint_id="A-RETAIL", technology="4G", service_type="mobile_data", coverage_regime="acma_2026",
                       regime_evidence_url="https://example.org/synthetic-standard", original_label=tier, standard_tier=tier, source_threshold=None,
                       map_reference_date="2026-07-01", publication_date="2026-07-02", model_version="synthetic-tier-v1", coverage_domain_id=domain["coverage_domain_id"],
                       indoor_outdoor="outdoor_ground_level", geometry=self.polygons[i])
            rows.append(row)
        if variant:
            variant(rows)
        asset = self.source(name, {"coverage_domain": [domain], "coverage_prediction": rows}, "coverage_reference")
        geo = self.base["tables"]["coverage_prediction"]["geo"]
        bundle = {"schema_version": "0.1.0", "bundle_kind": "canonical", "tables": {
            "source_release": {"rows": [asset["receipt"]]}, "coverage_domain": {"rows": [domain], "geo": geo},
            "coverage_prediction": {"rows": rows, "geo": geo}}}
        path = self.work / "sources" / (name + "-bundle.json")
        save(path, bundle)
        fields = ["source_release_id", "operator_id", "host_network_id", "brand_id", "network_sharing_group", "footprint_id", "technology", "service_type", "coverage_regime", "model_version", "map_reference_date", "indoor_outdoor"]
        return {"path": str(path), "sha256": sha(path)}, asset, {k: rows[0][k] for k in fields}

    def origin_rows(self, populations=(40, 30, 20, 30)):
        origins, population_rows = [], []
        for i, count in enumerate(populations):
            population = copy.deepcopy(self.base["tables"]["population"]["rows"][0])
            population.update(area_type="MB", area_code=f"M{i}", geography_version="ASGS2021", population_concept="usual_residence", reference_period=PERIOD,
                              period_type="instant", date_precision="day", source_count=count, source_count_status="observed" if count is not None else "unknown",
                              population_estimate=None, population_estimate_status="not_collected", value_status="observed" if count is not None else "unknown", allocation_method=None)
            population_rows.append(population)
            origin = copy.deepcopy(self.care["tables"]["care_origin"]["rows"][0])
            origin.update(area_type="MB", area_code=f"M{i}", geography_version="ASGS2021", population_concept="usual_residence", population_basis="source_count", reference_period=PERIOD,
                          origin_id=f"O{i}", origin_method="qualified_population_point", sampling_weight=1.0, population=count,
                          population_status="estimated" if count is not None else "unknown", geometry=self.points[i])
            origins.append(origin)
        return population_rows, origins

    def routes(self, origins, durations=(900, 2700, 4500, None)):
        rows = []
        for i, origin in enumerate(origins):
            for facility in self.facilities:
                if facility["facility_version"] != "v1":
                    continue
                duration = durations[i]
                if facility["facility_id"] == "H2" and duration is not None:
                    duration += 600
                row = copy.deepcopy(self.base["tables"]["route_time"]["rows"][0])
                row.update(graph_version=GRAPH, origin_id=origin["origin_id"], facility_id=facility["facility_id"], facility_version=facility["facility_version"],
                           scenario_id="baseline", profile_hash=PROFILE, duration_s=duration, duration_s_status="estimated" if duration is not None else "unknown",
                           distance_m=1000 if duration is not None else None, distance_m_status="estimated" if duration is not None else "unknown",
                           origin_snap_distance_m=5, origin_snap_distance_m_status="estimated", destination_snap_distance_m=5,
                           destination_snap_distance_m_status="estimated", route_status="reachable" if duration is not None else "unknown", closure_set_hash=None, geometry=None)
                rows.append(row)
        return rows

    def cohort(self, name, populations=(40, 30, 20, 30), durations=(900, 2700, 4500, None), edit_origins=None, edit_routes=None):
        pop_rows, origins = self.origin_rows(populations)
        if edit_origins:
            edit_origins(origins)
        pop = self.canonical(name + "-population", "population", pop_rows, [self.area_dep])
        origin = self.canonical(name + "-origins", "care_origin", origins, [pop])
        routes = self.routes(origins, durations)
        if edit_routes:
            edit_routes(routes)
        route = self.canonical(name + "-routes", "route_time", routes, [origin, self.facility_dep])
        return route, origin, routes

    def crosswalk(self, name="synthetic-care-crosswalk", split=False, residual=0, zero_first=False):
        rows = []
        choices = [(0, "A", .6), (0, "B", .4-residual)] if split else [(i, "T", 1.0) for i in range(4)]
        for i, target, weight in choices:
            row = copy.deepcopy(self.base["tables"]["area_crosswalk"]["rows"][0])
            row.update(source_area_type="MB", source_area_code=f"M{i}", source_geography_version="ASGS2021", target_area_type="SA2", target_area_code=target,
                       target_geography_version="ASGS2021", weight=weight, weight_basis="population", reference_period=PERIOD, period_type="instant", date_precision="day",
                       method="Independently authored synthetic population weights", uncovered_weight=residual, quality_status="estimated")
            if zero_first and i == 0:
                row.update(weight=0.0, uncovered_weight=1.0)
            rows.append(row)
        return self.canonical(name, "area_crosswalk", rows, [self.area_dep])

    def context(self, coarse_only=False):
        suffix = "coarse" if coarse_only else "exact"
        workforce = copy.deepcopy(self.care["tables"]["workforce_area"]["rows"][0])
        workforce.update(area_type="SA3" if coarse_only else "SA2", area_code="COARSE" if coarse_only else "T", geography_version="ASGS2021", reference_period="2026-Q1",
                         native_support="SA3:COARSE@ASGS2021" if coarse_only else "SA2:T@ASGS2021")
        dep = self.canonical("synthetic-care-workforce-" + suffix, "workforce_area", [workforce], [self.area_dep])
        use = copy.deepcopy(self.care["tables"]["service_use_area"]["rows"][0])
        use.update(area_type=workforce["area_type"], area_code=workforce["area_code"], geography_version="ASGS2021", reference_period="2026-Q1")
        dep = self.canonical("synthetic-care-use-" + suffix, "service_use_area", [use], [dep])
        classification = copy.deepcopy(self.base["tables"]["classification"]["rows"][0])
        classification.update(area_type=workforce["area_type"], area_code=workforce["area_code"], geography_version="ASGS2021",
                              classification_id="MMM", classification_version="MMM2023", class_code="3", class_label="Synthetic MMM 3",
                              assignment_method="Authored exact native-area classification", assigned_weight=1.0,
                              assigned_weight_status="observed", value_status="observed")
        dep = self.canonical("synthetic-care-classification-" + suffix, "classification", [classification], [dep])
        covariate = copy.deepcopy(self.base["tables"]["covariate"]["rows"][0])
        covariate.update(area_type=workforce["area_type"], area_code=workforce["area_code"], geography_version="ASGS2021",
                         variable_id="irsd_score", reference_period=PERIOD, period_type="instant", date_precision="day", stratum_id="all",
                         value=1059.6, unit="index_score", numerator=None, numerator_status="not_applicable", denominator=None,
                         denominator_status="not_applicable", value_status="observed", native_support=workforce["native_support"], definition_version="synthetic-irsd-v1")
        dep = self.canonical("synthetic-care-covariate-" + suffix, "covariate", [covariate], [dep])
        return dep

    def prepare(self):
        self.polygons = [self.rectangle(100*i, 100*(i+1)) for i in range(4)]
        self.points = [self.geometry(f"POINT({1000050+100*i} -2999750)") for i in range(4)]
        self.region = self.rectangle(0, 400)
        areas = []
        for kind, code, geometry in [("MB", f"M{i}", self.polygons[i]) for i in range(4)] + [("SA2", c, self.region) for c in ["T", "A", "B"]] + [("SA3", "COARSE", self.region)]:
            row = copy.deepcopy(self.base["tables"]["area"]["rows"][0])
            row.update(area_type=kind, area_code=code, geography_version="ASGS2021", geometry=geometry, valid_from="2021-07-01", valid_to=None)
            areas.append(row)
        self.area_dep = self.canonical("synthetic-care-areas", "area", areas)
        template = copy.deepcopy(self.care["tables"]["facility"]["rows"][0])
        self.facilities = []
        for name in ["H1", "H2", "CLOSED", "HOURS_UNKNOWN", "SNAPSHOT", "STALE", "EXPIRED", "FUTURE", "GP1", "PHARM1"]:
            row = copy.deepcopy(template)
            row.update(facility_id=name, facility_version="v1", source_facility_id=name, source_service_id=name, source_location_id="shared-location",
                       service_type="gp" if name == "GP1" else "pharmacy" if name == "PHARM1" else "hospital", operational_status="open", verification_date="2026-12-01",
                       opening_hours="24/7", hours_status="observed", valid_from="2020-01-01", valid_to=None, geometry=self.points[0])
            if name == "CLOSED": row["operational_status"] = "closed"
            if name == "HOURS_UNKNOWN": row.update(opening_hours=None, hours_status="unknown")
            if name == "SNAPSHOT": row.update(operational_status="not_marked_closed", verification_date=None, opening_hours=None, hours_status="unknown")
            if name == "STALE": row["verification_date"] = "2020-01-01"
            if name == "EXPIRED": row["valid_to"] = "2026-01-01"
            if name == "FUTURE": row["valid_from"] = "2027-01-01"
            self.facilities.append(row)
        newer = copy.deepcopy(self.facilities[0]); newer["facility_version"] = "v2"; self.facilities.append(newer)
        self.facility_dep = self.canonical("synthetic-care-facilities", "facility", self.facilities)
        self.route_dep, self.origin_dep, self.route_rows = self.cohort("synthetic-care-baseline")
        self.crosswalk_dep = self.crosswalk()
        self.context_dep = self.context()
        self.coverage = self.make_coverage()

    def job(self, threshold=1800, route=None, coverage=None, crosswalk=None, context=None):
        covdep, covasset, selection = coverage or self.coverage
        p = {"scenario_id": "drive30" if threshold == 1800 else "drive60", "graph_version": GRAPH, "profile_hash": PROFILE, "route_scenario_id": "baseline",
             "facility_versions": [{"facility_id": f, "facility_version": "v1"} for f in ["H1", "H2"]], "service_type": "hospital", "facility_scope": "synthetic_services",
             "as_of_date": "2026-12-15", "origin_method": "qualified_population_point", "population_basis": "source_count", "population_concept": "usual_residence",
             "reference_period": PERIOD, "threshold_s": threshold, "coverage_definition": "basic_or_none", "max_snap_distance_m": 100,
             "opening_hours_policy": "reported_status", "freshness_max_days": None, "origin_run_id": None, "coverage_selection": selection,
             "target_area_type": "SA2", "target_geography_version": "ASGS2021", "crosswalk_weight_basis": "population", "crosswalk_reference_period": PERIOD,
             "context": {"workforce_reference_period": "2026-Q1", "service_use_reference_period": "2026-Q1",
                         "covariates": [{"variable_id": "irsd_score", "reference_period": PERIOD, "definition_version": "synthetic-irsd-v1", "stratum_id": "all"}],
                         "classifications": [{"classification_id": "MMM", "classification_version": "MMM2023"}]}}
        return {"operation": "care-access", "assets": [covasset], "parameters": p,
                "dependencies": [route or self.route_dep, crosswalk or self.crosswalk_dep, context or self.context_dep, covdep]}

    def check_unknown(self, name, job, expected=120, reason=None):
        output, detail = self.run(name, job)
        row = self.one(output)
        close(row["unknown_population"], expected)
        if reason:
            assert detail["facility_selection"]["excluded_counts"].get(reason) or detail["route_summary"]["candidate_route_problem_counts"].get(reason), detail
        self.record(name, {"unknown_population": expected, "finite_population": row["finite_route_evaluable_population"], "reason": reason})
        return output, detail

    def synthetic(self):
        self.prepare()
        j30, j60 = self.job(1800), self.job(3600)
        protocol = {"protocol_id": "synthetic-care-reference-v1", "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "scope": "Known synthetic reference examples, declared before care-access execution; source values intentionally known.",
                    "scenarios": [{"scenario_id": j["parameters"]["scenario_id"], "settings": scientific_settings(j["parameters"])} for j in [j30, j60]]}
        self.protocol = self.work / "sources/method-protocol.json"; save(self.protocol, protocol)
        for j in [j30, j60]: j["parameters"]["protocol"] = {"path": str(self.protocol), "sha256": sha(self.protocol)}
        o30, d30 = self.run("known-120-drive30", j30); r30 = self.one(o30)
        for key, expected in {"total_population": 120, "finite_route_evaluable_population": 90, "joint_evaluable_population": 90,
                              "joint_flagged_population": 50, "unknown_population": 30, "unreachable_population": 0,
                              "joint_fraction_evaluable": 50/90, "joint_fraction_total": 50/120}.items(): close(r30[key], expected)
        assert d30["protocol_binding"]["status"] == "matched"
        h30 = self.verify(o30)
        self.record("known_120_person_30_minute_partition", {"output": str(o30), "flagged": 50, "evaluable": 90, "unknown": 30, "protocol": "matched"})
        o60, d60 = self.run("known-120-drive60", j60); r60 = self.one(o60)
        close(r60["joint_flagged_population"], 20); close(r60["unknown_population"], 30)
        assert d30["comparison_identity"] == d60["comparison_identity"]
        self.verify(o60)
        self.record("same_support_30_60_monotonic_comparison", {"drive30": 50, "drive60": 20, "unknown_both": 30, "comparison_identity": d30["comparison_identity"], "output": str(o60)})
        context = d30["groups"][0]["context"]
        workforce, = context["workforce"]["rows"]; use, = context["service_use"]["rows"]
        assert (workforce["headcount"], workforce["headcount_status"], workforce["fte"], workforce["fte_status"]) == (8, "observed", None, "suppressed")
        assert (use["modality"], use["services"], use["patients"], use["patients_status"]) == ("telephone", 100, None, "unknown")
        assert context["classifications"][0]["rows"][0]["class_code"] == "3"
        close(context["covariates"][0]["rows"][0]["value"], 1059.6)
        self.record("native_context_preserves_suppression_and_modality", {"headcount": 8, "fte_status": "suppressed", "telephone_services": 100, "patients": None})
        save(self.work / "report-producer-handoff.json", {"drive30": str(o30 / "bundle.json"), "drive60": str(o60 / "bundle.json"), "protocol": str(self.protocol), "comparison_identity": d30["comparison_identity"]})
        replay, _ = self.run("known-120-drive30-replay", j30)
        assert self.verify(replay) == h30
        self.record("exact_replay_and_physical_geoparquet", {"content_sha256": h30, "crs": "EPSG:7844", "geometry_storage": "BYTE_ARRAY"})
        reordered = copy.deepcopy(j30); reordered["parameters"]["facility_versions"].reverse()
        perm, pd = self.run("facility-order-invariance", reordered)
        rr = self.one(perm)
        for k, v in r30.items():
            if k not in ["access_id", "run_id"]: assert rr[k] == v, (k, rr[k], v)
        assert pd["comparison_identity"] == d30["comparison_identity"] and pd["protocol_binding"]["status"] == "matched"
        self.record("facility_order_preserves_scientific_result", {"comparison_identity": pd["comparison_identity"], "source_run_identity_remains_explicit": True})
        j = self.job(); j["parameters"]["coverage_selection"] = None
        _, detail = self.check_unknown("absent-coverage-remains-unknown", j)
        assert detail["protocol_binding"]["status"] == "not_supplied"
        legacy = self.make_coverage("synthetic-care-legacy", lambda rows: [r.update(coverage_regime="carrier_legacy", standard_tier=None, original_label="legacy-covered", indoor_outdoor="outdoor") for r in rows])
        output, _ = self.check_unknown("legacy-is-not-an-acma-tier", self.job(coverage=legacy))
        assert self.one(output)["coverage_regime"] == "carrier_legacy"
        def conflict(rows):
            extra = copy.deepcopy(rows[0]); extra.update(coverage_feature_id="conflict-basic", standard_tier="basic", original_label="basic"); rows.append(extra)
        conflicting = self.make_coverage("synthetic-care-conflict", conflict)
        output, detail = self.check_unknown("conflicting-point-tiers", self.job(coverage=conflicting), 70)
        assert detail["coverage_summary"]["origin_counts"]["conflicting_explicit_tiers"] == 1
        boundary = self.geometry("POINT(1000100 -3000000)")
        dep, _, _ = self.cohort("exact-boundary", edit_origins=lambda rows: rows[0].update(geometry=boundary))
        # Surround the tested feature vertex with the domain. A straight
        # projected domain edge becomes a different geographic chord from
        # the adjacent short feature edges, so its own boundary is not an
        # independent oracle for this exact feature-boundary test.
        wide_domain = self.geometry("POLYGON((999900 -3000100,1000500 -3000100,1000500 -2999400,999900 -2999400,999900 -3000100))", True)
        boundary_coverage = self.make_coverage("synthetic-care-boundary-domain", domain_geometry=wide_domain)
        output, detail = self.check_unknown("different-tiers-on-exact-shared-boundary", self.job(route=dep, coverage=boundary_coverage), 70)
        assert detail["coverage_summary"]["origin_counts"]["conflicting_explicit_tiers"] == 1
        def duplicate(rows):
            extra = copy.deepcopy(rows[1]); extra["coverage_feature_id"] = "duplicate-basic"; rows.append(extra)
        duplicated = self.make_coverage("synthetic-care-duplicate", duplicate)
        output, _ = self.run("duplicate-tier-does-not-duplicate-population", self.job(coverage=duplicated))
        close(self.one(output)["joint_flagged_population"], 50); close(self.one(output)["total_population"], 120)
        self.record("duplicate_tier_support_conserves_population", {"flagged": 50, "total": 120})
        moderate = self.make_coverage("synthetic-care-moderate", lambda rows: rows[1].update(standard_tier="moderate", original_label="moderate"))
        job = self.job(coverage=moderate); output, _ = self.run("moderate-excluded-baseline", job); close(self.one(output)["joint_flagged_population"], 20)
        job["parameters"]["coverage_definition"] = "basic_moderate_or_none"; output, _ = self.run("moderate-included-sensitivity", job); close(self.one(output)["joint_flagged_population"], 50)
        self.record("moderate_sensitivity_is_explicit", {"baseline_flagged": 20, "sensitivity_flagged": 50})
        basic = self.make_coverage("synthetic-care-all-basic", lambda rows: [r.update(standard_tier="basic", original_label="basic") for r in rows])
        for duration, threshold, expected in [(1800,1800,0),(1801,1800,1),(3600,3600,0),(3601,3600,1)]:
            route, _, _ = self.cohort(f"boundary-{duration}-{threshold}", (1,), (duration,))
            j=self.job(threshold, route=route, coverage=basic); j["parameters"]["facility_versions"]=[{"facility_id":"H1","facility_version":"v1"}]
            o,_=self.run(f"strict-{duration}-{threshold}",j);close(self.one(o)["joint_flagged_population"],expected)
        self.record("strict_1800_1801_3600_3601_boundaries", {"expected_flagged":[0,1,0,1]})
        def unreachable(rows):
            for row in rows: row.update(route_status="unreachable",duration_s=None,duration_s_status="not_applicable",distance_m=None,distance_m_status="not_applicable")
        route,_,_=self.cohort("unreachable-ten",(10,),(None,),edit_routes=unreachable)
        output,_=self.run("known-unreachable-ten",self.job(route=route,coverage=basic));row=self.one(output)
        close(row["unreachable_population"],10);close(row["unknown_route_population"],0);close(row["finite_route_evaluable_population"],0)
        assert row["joint_fraction_evaluable"] is None and row["joint_fraction_evaluable_status"]=="not_applicable"
        self.record("unreachable_is_not_unknown_zero_or_infinite_time", {"unreachable":10,"unknown_route":0,"conditional_fraction":None})
        for label, edit, reason in [
            ("missing-competitor",lambda rows: rows.__setitem__(slice(None),[r for r in rows if not(r["origin_id"]=="O0" and r["facility_id"]=="H2")]),"missing_candidate_route"),
            ("excessive-snap",lambda rows:[r.update(origin_snap_distance_m=101) for r in rows if r["origin_id"]=="O0" and r["facility_id"]=="H1"],"snap_limit_exceeded"),
            ("unknown-snap",lambda rows:[r.update(destination_snap_distance_m=None,destination_snap_distance_m_status="unknown") for r in rows if r["origin_id"]=="O0" and r["facility_id"]=="H1"],"unknown_snap_distance")]:
            dep=self.canonical(label+"-routes","route_time",self.edited_routes(edit),[self.origin_dep,self.facility_dep])
            self.check_unknown(label,self.job(route=dep),70,reason)
        for field,value in [("graph_version","different-graph"),("profile_hash","c"*64),("route_scenario_id","different-scenario")]:
            job=self.job();job["parameters"][field]=value;output,_=self.run("wrong-"+field,job);close(self.one(output)["unknown_route_population"],120)
        self.record("route_graph_profile_and_scenario_are_exact", {"unknown_route_population":120,"mismatched_dimensions":3})
        j=self.job();j["parameters"]["facility_versions"]=[{"facility_id":"H1","facility_version":"v2"}]
        self.check_unknown("new-facility-version-cannot-reuse-old-route",j)
        for facility, policy, reason in [("CLOSED","reported_status","closed"),("EXPIRED","reported_status","validity_expired"),("FUTURE","reported_status","validity_not_started"),("HOURS_UNKNOWN","verified_24h","unknown_opening_hours")]:
            j=self.job();j["parameters"].update(facility_versions=[{"facility_id":facility,"facility_version":"v1"}],opening_hours_policy=policy)
            self.check_unknown("exclude-"+facility.lower(),j,reason=reason)
        j=self.job();j["parameters"].update(facility_versions=[{"facility_id":"SNAPSHOT","facility_version":"v1"}]);o,d=self.run("reported-snapshot-baseline",j)
        close(self.one(o)["joint_flagged_population"],50);assert d["facility_selection"]["eligible_versions"][0]["operational_status"]=="not_marked_closed"
        self.record("snapshot_status_is_admitted_only_as_reported", {"flagged":50,"verification_date":None,"operational_status":"not_marked_closed"})
        j["parameters"]["freshness_max_days"]=30;self.check_unknown("unknown-verification-excluded-by-freshness",j,reason="unknown_verification_date")
        j=self.job();j["parameters"].update(facility_versions=[{"facility_id":"STALE","facility_version":"v1"}],freshness_max_days=30);self.check_unknown("stale-facility-excluded",j,reason="stale_verification")
        j=self.job();j["parameters"].update(service_type="gp",facility_versions=[{"facility_id":"GP1","facility_version":"v1"},{"facility_id":"PHARM1","facility_version":"v1"}]);o,d=self.run("colocated-services-retain-class",j)
        assert d["facility_selection"]["eligible_count"]==1 and d["facility_selection"]["excluded_counts"]["service_type_mismatch"]==1
        self.record("colocated_gp_and_pharmacy_remain_distinct", {"eligible_gp":1,"excluded_pharmacy":1})
        missing,_,_=self.cohort("missing-population",(None,30,20,30))
        o,d=self.run("missing-population-suppresses-aggregate",self.job(route=missing));row=self.one(o)
        for field in ["total_population","finite_route_evaluable_population","joint_flagged_population","unknown_population","unreachable_population","joint_fraction_evaluable","joint_fraction_total"]:assert row[field] is None,(field,row[field])
        assert row["unknown_population_origins"]==1;close(d["groups"][0]["partial_known_population"],80)
        self.record("missing_population_never_becomes_zero", {"unknown_population_origins":1,"partial_known_population":80,"all_published_population_totals":None})
        one,_,_=self.cohort("split-population",(100,),(2700,))
        for residual in [0,.1]:
            cross=self.crosswalk("split-crosswalk-"+str(residual),True,residual)
            o,d=self.run("split-result-"+str(residual),self.job(route=one,coverage=basic,crosswalk=cross));rows=self.access_rows(o)
            assert {x["area_code"] for x in rows}=={"A","B"};values={x["area_code"]:x["total_population"] for x in rows}
            close(values["A"],60);close(values["B"],40-100*residual);close(d["allocation"]["uncovered_known_population"],100*residual)
        self.record("crosswalk_60_40_and_uncovered_mass", {"full":[60,40],"partial":[60,30],"uncovered":10})
        zero=self.crosswalk("zero-weight-crosswalk",zero_first=True)
        o,d=self.run("zero-weight-target-is-unallocated",self.job(crosswalk=zero))
        close(self.one(o)["total_population"],80)
        for field,expected in {"input_known_population":120,"allocated_known_population":80,"uncovered_known_population":40}.items():
            close(d["allocation"][field],expected)
        assert d["allocation"]["unallocated_origins"]==1
        self.record("zero_weight_targets_are_unallocated", {"input":120,"allocated":80,"uncovered":40,"unallocated_origins":1})
        coarse=self.context(True);o,d=self.run("coarse-context-not-downscaled",self.job(context=coarse));context=d["groups"][0]["context"]
        assert context["workforce"]["status"]=="unavailable" and context["service_use"]["status"]=="unavailable"
        assert context["workforce"]["rows"]==[] and context["service_use"]["rows"]==[]
        assert context["classifications"][0]["rows"]==[] and context["covariates"][0]["rows"]==[]
        self.record("coarse_context_is_not_an_exact_area_observation", {"workforce":"unavailable","service_use":"unavailable"})
        future=self.job();future["parameters"].update(as_of_date="2026-06-01",facility_versions=[{"facility_id":"SNAPSHOT","facility_version":"v1"}])
        output,detail=self.run("future-map-reference-is-unknown",future)
        close(self.one(output)["unknown_coverage_population"],120);close(self.one(output)["finite_route_evaluable_population"],90)
        assert detail["coverage_summary"]["origin_counts"]["map_reference_after_as_of"]==4
        self.record("future_map_is_not_current_predicted_evidence", {"unknown_coverage_population":120,"finite_route_population":90})
        wrong=copy.deepcopy(j30);wrong["parameters"]["threshold_s"]=3600;self.run("protocol-settings-mismatch",wrong,"selected scenario settings differ from method protocol")
        wrong=copy.deepcopy(j30);wrong["parameters"]["protocol"]["sha256"]="0"*64;self.run("protocol-checksum-mismatch",wrong,"method protocol checksum mismatch")
        wrong=self.job();del wrong["parameters"]["coverage_selection"]["brand_id"];self.run("nullable-network-field-must-be-explicit",wrong,"coverage_selection requires explicit brand_id")

    def edited_routes(self, edit):
        rows=copy.deepcopy(self.route_rows);edit(rows);return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary",type=Path,default=ROOT/"target/debug/dhe")
    parser.add_argument("--runtime",type=Path,default=ROOT/"runtime.local.json")
    parser.add_argument("--work-dir",type=Path,required=True)
    args=parser.parse_args()
    q=Qualification(args.binary,args.runtime,args.work_dir)
    try:
        q.synthetic()
    except Exception as exc:
        save(q.work/"qualification.json",{"status":"failed","checks_passed":len(q.results),"checks":q.results,"binary_sha256":sha(q.binary),"error":str(exc)})
        raise
    save(q.work/"qualification.json",{"status":"passed","checks_passed":len(q.results),"checks":q.results,"binary_sha256":sha(q.binary),"runtime_sha256":sha(q.runtime),
        "scope":"Actual offline Rust CLI and native point coverage predicates on authored canonical route/population sources; no new OSRM or real-facility accuracy qualification."})
    print(json.dumps({"status":"passed","checks_passed":len(q.results),"work_dir":str(q.work)}),flush=True)


if __name__=="__main__":
    main()
