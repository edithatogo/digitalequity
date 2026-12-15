#!/usr/bin/env python3
"""Offline native acceptance for source-specific connectivity comparisons.

This developer driver creates synthetic sources or qualifies an already admitted
public slice, runs the actual Rust CLI, and retains its source/terms/manifest
chain. Native DuckDB constructs geometry; the synthetic numerical oracles below
are independently specified counts and populations. The dev-only audit oracle
uses mpmath for an independent meridian integral. It is not a production runtime
dependency. This driver acquires no data.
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
START, END = "2025-01-01T00:00:00Z", "2025-04-01T00:00:00Z"


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def close(actual, expected, tolerance=1e-7):
    assert actual is not None and abs(actual - expected) <= tolerance, (actual, expected)


def scenario(name="baseline", upload=5, latency=100, measure="rtt_ms", context="unloaded"):
    return {"threshold_scenario": {
        "scenario_id": name,
        "upload": {"threshold": upload, "comparison": ">=", "evidence_status": "scenario_only"},
        "latency": {"threshold": latency, "comparison": "<=", "evidence_status": "scenario_only"},
        "latency_measure": measure, "latency_context": context, "interpretation": "research_screening",
    }, "max_time_gap_days": 90}


class Qualification:
    def __init__(self, binary, runtime, work):
        self.runtime = runtime.resolve()
        self.config = read(self.runtime)
        self.work = work.resolve()
        self.work.mkdir(parents=True, exist_ok=False)
        (self.work / "jobs").mkdir()
        (self.work / "sources").mkdir()
        self.binary = self.work / "dhe-under-test"
        shutil.copy2(binary.resolve(), self.binary)
        self.terms = self.work / "sources" / "terms.txt"
        self.terms.write_text("Project-authored synthetic acceptance data. CC0-1.0. No real people or measurements.\n")
        self.base = read(ROOT / "fixtures/contracts/minimal.json")
        self.obs_template = read(ROOT / "fixtures/connectivity/minimal.json")["tables"]["connectivity_observation"]["rows"]
        self.results = []

    def record(self, name, details):
        result = {"case": name, "status": "passed", "details": details}
        self.results.append(result)
        print(json.dumps(result), flush=True)

    def native(self, sql):
        prefix = "SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; SET threads=1; LOAD " + literal(self.config["spatial"]["path"]) + "; "
        proc = subprocess.run([self.config["tools"]["duckdb"]["path"], "-no-init", "-json", ":memory:", "-c", prefix + sql], text=True, capture_output=True)
        assert proc.returncode == 0, proc.stderr
        return json.loads(proc.stdout or "[]")

    def geometry(self, wkt, source="EPSG:9473", multi=False):
        expression = "ST_GeomFromText(" + literal(wkt) + ")"
        if source != "EPSG:7844":
            expression = "ST_Transform(" + expression + "," + literal(source) + ",'EPSG:7844',always_xy:=true)"
        if multi:
            expression = "ST_Multi(" + expression + ")"
        return self.native("SELECT lower(ST_AsHEXWKB(" + expression + ")) g;")[0]["g"]

    def rectangle(self, xmin, xmax):
        x0, x1, y0, y1 = 1000000 + xmin, 1000000 + xmax, -3000000, -2999500
        return self.geometry(f"POLYGON(({x0} {y0},{x1} {y0},{x1} {y1},{x0} {y1},{x0} {y0}))", multi=True)

    def source(self, name, rows, role="table"):
        path = self.work / "sources" / (name + ".json")
        save(path, rows)
        receipt = copy.deepcopy(read(ROOT / "fixtures/foundation/runtime/job.json")["assets"][0]["receipt"])
        receipt.update(source_release_id=name, source_id=name, asset_uri=str(path), sha256=sha(path),
                       terms_sha256=sha(self.terms), observed_start=START, observed_end=END,
                       reference_period="2025Q1", period_type="quarter", date_precision="quarter",
                       limitations="Synthetic independent known counts and populations; no representativeness or clinical claim.")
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
            assert not output.exists(), "Rejected candidate must not publish a partial output"
            self.record(name, {"rejection": error, "no_partial_output": True})
            return None
        assert p.returncode == 0, (name, p.stderr)
        reply = json.loads(p.stdout)
        assert reply["status"] == "passed", reply
        return output, reply["diagnostics"]

    def canonical(self, name, table, rows, dependencies=()):
        asset = self.source(name, rows)
        output, _ = self.run(name + "-canonical", {"operation": "canonical-table", "assets": [asset], "parameters": {"table": table}, "dependencies": list(dependencies)})
        return {"path": str(output / "bundle.json"), "sha256": sha(output / "bundle.json")}, name

    def prepare(self):
        self.polygons = [self.rectangle(0, 200), self.rectangle(200, 800), self.rectangle(800, 1000)]
        self.region = self.rectangle(0, 1000)
        areas = []
        for kind, code, geometry in [("SA2", "T", self.region)] + [("MB", str(i), g) for i, g in enumerate(self.polygons)]:
            row = copy.deepcopy(self.base["tables"]["area"]["rows"][0])
            row.update(area_type=kind, area_code=code, geography_version="ASGS2021", geometry=geometry,
                       valid_from="2021-07-01", valid_to=None)
            areas.append(row)
        self.area_dep, _ = self.canonical("synthetic_areas", "area", areas)
        populations = []
        for i, count in enumerate([100, 300, 100]):
            row = copy.deepcopy(self.base["tables"]["population"]["rows"][0])
            row.update(area_type="MB", area_code=str(i), geography_version="ASGS2021", source_count=count,
                       reference_period="2021-08-10", period_type="instant", date_precision="day")
            populations.append(row)
        self.pop_dep, _ = self.canonical("synthetic_population", "population", populations, [self.area_dep])
        self.individual = copy.deepcopy(self.obs_template[:4])
        for i, row in enumerate(self.individual):
            row.update(geometry=self.geometry(f"POINT({1000050 + 200*i} -2999750)"), operator_id="MNO-A", host_network_id="MNO-A",
                       footprint_id="A-WHOLESALE-1", technology="4G", network_sharing_group=None, brand_id=None,
                       observed_start="2025-02-01T00:00:00Z", observed_end="2025-02-01T00:00:01Z", captured_at="2025-02-01T00:00:00Z")
        self.ind_dep, self.ind_source = self.canonical("synthetic_individual", "connectivity_observation", self.individual, [self.area_dep])
        # Coverage is an authored source-only bundle, with its source bytes and
        # terms also supplied directly to every dependent job. No orphan run.
        source = self.source("synthetic_coverage", {"declaration": "Complete synthetic MNO-A legacy footprint"}, "coverage_reference")
        domain = copy.deepcopy(self.base["tables"]["coverage_domain"]["rows"][0])
        domain.update(source_release_id="synthetic_coverage", run_id=None, geometry=self.region, observed_start=START, observed_end=END)
        coverage = copy.deepcopy(self.base["tables"]["coverage_prediction"]["rows"][0])
        coverage.update(source_release_id="synthetic_coverage", run_id=None, geometry=self.region, network_sharing_group=None,
                        brand_id=None, coverage_regime="carrier_legacy", standard_tier=None, original_label="Synthetic covered",
                        map_reference_date="2025-01-31", publication_date="2026-09-01", model_version="legacy-model-v1", indoor_outdoor="outdoor")
        geo = self.base["tables"]["coverage_prediction"]["geo"]
        bundle = {"schema_version": "0.1.0", "bundle_kind": "canonical", "tables": {
            "source_release": {"rows": [source["receipt"]]},
            "coverage_domain": {"rows": [domain], "geo": geo}, "coverage_prediction": {"rows": [coverage], "geo": geo},
        }}
        path = self.work / "sources" / "coverage-bundle.json"
        save(path, bundle)
        self.coverage_dep = {"path": str(path), "sha256": sha(path)}
        self.coverage_asset = source

    def job(self, source=None, dependency=None, kind="individual_test", metrics=None, coverage=True):
        p = {"observation_source_release_id": source or self.ind_source, "evidence_kind": kind,
             "area_type": "SA2", "geography_version": "ASGS2021", "area_codes": ["T"],
             "observed_start": START, "observed_end": END, "setting": "outdoor",
             "network": {"scope": "operator", "operator_id": "MNO-A", "host_network_id": "MNO-A", "footprint_id": "A-WHOLESALE-1",
                         "brand_id": None, "network_sharing_group": None, "technology": "4G", "technology_mode": None},
             "coverage": {"source_release_id": "synthetic_coverage", "coverage_regime": "carrier_legacy", "model_id": "legacy-model-v1", "map_reference_date": "2025-01-31"},
             "metrics": metrics or ["observed_test_failure_fraction"], "scenarios": [scenario()],
             "minimum_independent_units": 2, "uncertainty": {"method": "cluster_bootstrap", "replicates": 2000, "confidence_level": 0.95, "seed": 20261215}}
        assets, deps = [self.coverage_asset], [dependency or self.ind_dep, self.coverage_dep]
        if not coverage:
            del p["coverage"]
            p["network"] = dict.fromkeys(p["network"], None)
            p["network"]["scope"] = "network_agnostic"
            assets, deps = [], [dependency or self.ind_dep]
        return {"operation": "coverage-compare", "assets": assets, "parameters": p, "dependencies": deps}

    def discrepancy(self, output):
        return read(output / "bundle.json")["tables"]["coverage_discrepancy"]["rows"]

    def verify(self, output):
        proc = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify", "--input", str(output / "manifest.json")], cwd=ROOT, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        manifest = read(output / "manifest.json")
        item = next(o for o in manifest["outputs"] if o["table"] == "coverage_discrepancy")
        assert sha(output / item["path"]) == item["sha256"]
        physical = self.native("SELECT type FROM parquet_schema(" + literal(output / item["path"]) + ") WHERE name='geometry';")
        assert physical == [{"type": "BYTE_ARRAY"}]
        meta = self.native("SELECT decode(value) v FROM parquet_kv_metadata(" + literal(output / item["path"]) + ") WHERE decode(key)='geo';")
        geo = json.loads(meta[0]["v"])
        assert geo["columns"]["geometry"]["crs"]["id"] == {"authority": "EPSG", "code": 7844}
        assert manifest["parameters"]["minimum_independent_units"] >= 2
        return item["content_sha256"]

    def changed_individual(self, name, edit):
        rows = copy.deepcopy(self.individual)
        edit(rows)
        dep, source = self.canonical(name + "-source", "connectivity_observation", rows, [self.area_dep])
        return self.job(source=source, dependency=dep)

    def excluded_case(self, name, edit, reason):
        output, _ = self.run(name, self.changed_individual(name, edit))
        row, = self.discrepancy(output)
        assert row["exclusion_counts"][reason] == 1 and sum(row["exclusion_counts"].values()) == 1
        assert row["n_observations"] == 4 and row["total_denominator"] == 3
        self.record(name, {"excluded_once": reason, "eligible": 3})

    def synthetic(self):
        self.prepare()
        output, diagnostics = self.run("four-tests", self.job())
        row, = self.discrepancy(output)
        close(row["value"], 2 / 3)
        assert [row[k] for k in ["numerator", "evaluated_denominator", "unknown_denominator", "total_denominator"]] == [2, 3, 1, 4]
        assert row["n_tests"] == 4 and row["n_independent_units"] == 3 and row["n_devices"] is None
        assert row["coverage_regime"] == "carrier_legacy" and row["uncertainty_status"] == "available"
        close(row["uncertainty_lower"], 0.5)
        close(row["uncertainty_upper"], 1.0)
        self.record("four_tests_and_independent_cluster_oracle", {"fraction": row["value"], "unknown_share": 0.25, "bootstrap_exact_support": [0.5, 2/3, 2/3, 1], "ci": [0.5, 1]})
        content = self.verify(output)
        repeat, _ = self.run("four-tests-replay", self.job())
        assert self.verify(repeat) == content
        assert self.discrepancy(repeat) == self.discrepancy(output)
        self.record("identical_job_replay_and_physical_geoparquet", {"content_sha256": content, "manifest_verified": True})
        permutation = self.changed_individual("permutation", lambda rows: rows.reverse())
        perm_output, _ = self.run("permutation", permutation)
        perm_row, = self.discrepancy(perm_output)
        # Reordered source bytes and new source identity must change provenance.
        # All estimands and statistical results must remain invariant.
        ignore = {"source_release_id", "run_id", "discrepancy_id"}
        assert {k:v for k,v in row.items() if k not in ignore} == {k:v for k,v in perm_row.items() if k not in ignore}
        self.record("source_permutation_preserves_semantics", {"values_and_uncertainty_equal": True, "source_hash_changes_are_retained": True})
        short = self.changed_individual("one-cluster", lambda rows: rows.__setitem__(slice(None), rows[:2]))
        out, _ = self.run("one-cluster", short)
        r, = self.discrepancy(out)
        assert r["n_tests"] == 2 and r["n_independent_units"] == 1 and r["value"] is None
        assert r["uncertainty_status"] == "insufficient_independent_support"
        self.record("two_tests_one_cluster", {"tests": 2, "independent": 1, "value": None})
        unknown_units=self.changed_individual("unresolved-independence",lambda rows:[r.update(n_independent_units=None,n_independent_units_status="unknown") for r in rows])
        out,_=self.run("unresolved-independence",unknown_units)
        r,=self.discrepancy(out)
        assert r["n_tests"]==4 and r["n_independent_units"] is None and r["value"] is None
        assert r["uncertainty_status"]=="unavailable" and r["uncertainty_lower"] is None
        assert [r[k] for k in ["numerator","evaluated_denominator","unknown_denominator","total_denominator"]]==[2,3,1,4]
        self.record("cluster_labels_do_not_override_unknown_independence",{"tests":4,"independent":None,"raw_counts":[2,3,1,4],"fraction_and_ci":"unavailable"})
        unknown_only=self.changed_individual("zero-evaluable-cluster",lambda rows:rows.__setitem__(slice(None),[rows[0],rows[1],rows[3]]))
        out,_=self.run("zero-evaluable-cluster",unknown_only)
        r,=self.discrepancy(out)
        assert r["n_tests"]==3 and r["n_independent_units"]==2 and r["value"] is None
        assert r["uncertainty_status"]=="insufficient_independent_support"
        assert [r[k] for k in ["numerator","evaluated_denominator","unknown_denominator","total_denominator"]]==[1,2,1,3]
        self.record("unknown_only_cluster_does_not_pass_evaluable_minimum",{"all_declared_clusters":2,"evaluable_clusters":1,"unknown_tests":1,"fraction":None})
        self.excluded_case("unknown-carrier", lambda rows: rows[0].update(operator_id=None), "network_mismatch")
        self.excluded_case("wrong-rat", lambda rows: rows[0].update(technology="5G"), "technology_mismatch")
        self.excluded_case("wrong-setting", lambda rows: rows[0].update(setting="indoor"), "setting_mismatch")
        self.excluded_case("wrong-time", lambda rows: rows[0].update(observed_start="2024-02-01T00:00:00Z", observed_end="2024-02-01T00:00:01Z", captured_at="2024-02-01T00:00:00Z"), "time_mismatch")
        self.excluded_case("incompatible-latency", lambda rows: rows[0].update(latency_context="loaded"), "incompatible_latency")
        bad_regime = self.job()
        bad_regime["parameters"]["coverage"]["coverage_regime"] = "acma_2026"
        out, _ = self.run("wrong-regime", bad_regime)
        r, = self.discrepancy(out)
        assert r["exclusion_counts"]["regime_mismatch"] == 4 and r["value"] is None
        assert r["coverage_regime"] == "carrier_legacy" and r["map_model_id"] == "legacy-model-v1" and r["map_reference_date"] == "2025-01-31"
        self.record("regime_is_metadata_not_publication_date", {"legacy_downloaded_in_2026_remains_legacy": True, "wrong_regime_excluded": 4})
        for field, wrong, reason in [("model_id","unavailable-model","regime_mismatch"),("map_reference_date","2024-01-31","time_mismatch")]:
            bad=self.job()
            bad["parameters"]["coverage"][field]=wrong
            out,_=self.run("wrong-"+field,bad)
            r,=self.discrepancy(out)
            assert r["exclusion_counts"][reason] == 4 and r["value"] is None
            assert r["coverage_regime"] == "carrier_legacy" and r["map_model_id"] == "legacy-model-v1" and r["map_reference_date"] == "2025-01-31"
            self.record("actual-map-identity-retained-"+field,{"unavailable_requested":wrong,"actual_model":"legacy-model-v1","actual_date":"2025-01-31","all_excluded":True})
        too_close = self.job()
        too_close["parameters"]["scenarios"] = [dict(scenario("time-" + str(gap)), max_time_gap_days=gap) for gap in [0, 31, 90]]
        out, _ = self.run("predeclared-map-gaps", too_close)
        timed = {r["max_time_gap_days"]:r for r in self.discrepancy(out)}
        assert timed[0]["exclusion_counts"]["time_mismatch"] == 4 and timed[0]["total_denominator"] == 0
        close(timed[31]["value"],2/3)
        close(timed[90]["value"],2/3)
        self.record("predeclared_time_sensitivity", {"maximum_gap_days": [0,31,90], "excluded": [4,0,0]})
        coarse = self.job()
        coarse["parameters"]["evidence_kind"] = "region_aggregate"
        self.run("coarse-support-rejected", coarse, error="unsupported native support")
        self.run("map-free-individual-rate-rejected", self.job(coverage=False), error="requires matched predicted-covered support")
        self.tile_population()
        self.native_context()
        self.audit_lengths()
        return output, diagnostics

    def tile_rows(self):
        rows = []
        for i, (upload, latency) in enumerate([(4.9, 90), (5, 100), (None, 80), (4.9, 90)]):
            row = copy.deepcopy(self.obs_template[0])
            row.update(observation_id=f"tile-{i}", source_record_id=f"tile-{i}", metric_support_id=f"native-tile-{i}",
                       evidence_kind="tile_aggregate", geometry=self.polygons[i % 3], statistic_kind="mean", joint_support="marginal_aggregate",
                       observed_start=START, observed_end=END, captured_at=None, source_timezone=None,
                       date_precision="quarter", time_normalization="calendar_interval_utc", setting="unknown",
                       upload_mbps=upload, upload_status="observed" if upload is not None else "unknown",
                       rtt_ms=None, rtt_status="unknown", source_rtt_metric=None, source_rtt_unit=None,
                       source_latency_ms=latency, source_latency_status="observed", source_latency_metric="synthetic_source_latency", source_latency_unit="ms",
                       latency_context="source_default", cluster_id=None, n_independent_units=None, n_independent_units_status="unknown",
                       n_tests=10, n_devices=5, native_resolution_m=500, native_resolution_status="observed")
            rows.append(row)
        return rows

    def tile_population(self):
        rows = self.tile_rows()
        dependency, source = self.canonical("synthetic_tiles", "connectivity_observation", rows, [self.pop_dep])
        job = self.job(source, dependency, "tile_aggregate", ["mean_tile_threshold_flag", "population_weighted_screening_exposure"], coverage=False)
        p = job["parameters"]
        p.update(setting="unknown", uncertainty={"method": "none"}, minimum_independent_units=20,
                 population={"area_type": "MB", "geography_version": "ASGS2021", "population_concept": "usual_residence", "reference_period": "2021-08-10"},
                 scenarios=[scenario(), scenario("source-latency", measure="source_latency_ms", context="source_default")])
        output, diagnostics = self.run("population-and-tile-means", job)
        results = self.discrepancy(output)
        selected = [r for r in results if r["threshold_scenario"]["scenario_id"] == "source-latency"]
        population, = [r for r in selected if r["metric_id"] == "population_weighted_screening_exposure"]
        for name, expected in [("numerator", 100), ("evaluated_denominator", 400), ("unknown_denominator", 100), ("total_denominator", 500), ("value", 0.25)]:
            close(population[name], expected, 1e-6)
        assert population["n_devices"] is None and population["n_independent_units"] is None
        assert population["uncertainty_status"] == "unavailable"
        tiles = [r for r in selected if r["metric_id"] == "mean_tile_threshold_flag"]
        assert len(tiles) == 4
        for tile in tiles:
            original = next(r for r in rows if r["metric_support_id"] == tile["metric_support_id"])
            assert tile["geometry"] == original["geometry"] and tile["total_denominator"] == 1
            assert tile["n_tests"] == 10 and tile["n_independent_units"] is None
            assert tile["network_scope"] == "network_agnostic" and tile["coverage_source_release_id"] is None
        baseline = [r for r in results if r["threshold_scenario"]["scenario_id"] == "baseline"]
        assert all(r["value"] is None for r in baseline)
        baseline_population, = [r for r in baseline if r["metric_id"] == "population_weighted_screening_exposure"]
        close(baseline_population["unknown_denominator"], 500, 1e-6)
        estimate = next(e for g in diagnostics["groups"] if g["scenario_id"] == "source-latency" for e in g["estimates"] if e["metric_id"] == "population_weighted_screening_exposure")
        close(estimate["details"]["known_flagged_share_all_population"], 0.2, 1e-9)
        self.verify(output)
        self.record("population_mass_and_native_tile_mean_separation", {"population": [100, 400, 100, 500], "conditional": 0.25, "known_flagged_share_all": 0.2, "duplicate_support_counted_once": True, "missing_rtt_unknown_population": 500})
        # A pass/fail contradiction over the same support is explicitly unknown.
        conflict_rows = copy.deepcopy(rows)
        conflict_rows[3]["upload_mbps"] = 6
        dep, src = self.canonical("synthetic_conflict_tiles", "connectivity_observation", conflict_rows, [self.pop_dep])
        conflict = copy.deepcopy(job)
        conflict["dependencies"] = [dep]
        conflict["parameters"]["observation_source_release_id"] = src
        out, _ = self.run("overlap-conflict", conflict)
        r, = [r for r in self.discrepancy(out) if r["metric_id"] == "population_weighted_screening_exposure" and r["threshold_scenario"]["scenario_id"] == "source-latency"]
        close(r["numerator"], 0, 1e-6)
        close(r["evaluated_denominator"], 300, 1e-6)
        close(r["unknown_denominator"], 200, 1e-6)
        self.record("conflicting_overlap_is_unknown", {"failing": 0, "evaluated": 300, "unknown": 200, "total": 500})
        # Preserve the original accepted population table and admit new, clearly
        # distinct synthetic reference periods for two feasibility failures.
        populations = read(self.work / "sources" / "synthetic_population.json")
        partial = copy.deepcopy(populations[:2])
        for r in partial:
            r["reference_period"] = "2022-08-10"
        dep, _ = self.canonical("partial_population", "population", partial, [self.area_dep])
        partial_job = copy.deepcopy(job)
        partial_job["dependencies"].append(dep)
        partial_job["parameters"]["population"]["reference_period"] = "2022-08-10"
        self.run("partial-population-support-rejected", partial_job, error="do not completely cover selected area")
        unknown = copy.deepcopy(populations)
        for r in unknown:
            r["reference_period"] = "2023-08-10"
        unknown[-1].update(source_count=None, source_count_status="unknown", value_status="unknown")
        dep, _ = self.canonical("unknown_population", "population", unknown, [self.area_dep])
        unknown_job = copy.deepcopy(job)
        unknown_job["dependencies"].append(dep)
        unknown_job["parameters"]["population"]["reference_period"] = "2023-08-10"
        self.run("unknown-population-count-rejected", unknown_job, error="count is unknown/suppressed")
        wider = copy.deepcopy(job)
        wider["parameters"]["metrics"] = ["mean_tile_threshold_flag"]
        wider["parameters"]["observed_start"] = "2024-10-01T00:00:00Z"
        out, details = self.run("tile-period-not-reaggregated", wider)
        assert self.discrepancy(out) == []
        assert all(g["exclusion_counts"]["time_mismatch"] == 4 for g in details["groups"])
        self.record("whole_tile_period_is_not_reaggregated", {"wrong_window_excludes_all": 4, "output_rows": 0})

    def native_context(self):
        classification = copy.deepcopy(self.base["tables"]["classification"]["rows"][0])
        classification.update(area_type="SA2", area_code="T", geography_version="ASGS2021", classification_id="IRSD_NATIONAL_DECILE", classification_version="SEIFA2021", class_code="3", class_label="Synthetic national decile 3")
        covariate = copy.deepcopy(self.base["tables"]["covariate"]["rows"][0])
        covariate.update(area_type="SA2", area_code="T", geography_version="ASGS2021", variable_id="IRSD", reference_period="2021", definition_version="SEIFA2021", native_support="SA2:T@ASGS2021", unit="index", value=950, numerator=None, numerator_status="not_applicable", denominator=None, denominator_status="not_applicable")
        dep, _ = self.canonical("synthetic_stratum", "classification", [classification], [self.area_dep])
        dep, _ = self.canonical("synthetic_context", "covariate", [covariate], [dep])
        job = self.job()
        job["dependencies"].append(dep)
        job["parameters"].update(mmm_version="MMM2023", irsd_version="SEIFA2021", context_covariates=[{"variable_id":"IRSD", "reference_period":"2021", "definition_version":"SEIFA2021", "stratum_id":"all"}])
        out, diagnostics = self.run("native-context", job)
        row, = self.discrepancy(out)
        assert "MMM:MMM2023=unknown" in row["stratum_id"] and "IRSD_NATIONAL_DECILE:SEIFA2021=3" in row["stratum_id"]
        context = diagnostics["groups"][0]["native_context"]
        assert context[-1]["rows"][0]["value"] == 950
        self.record("native_classification_and_covariate_context", {"unavailable_mmm_not_borrowed": True, "national_decile": 3, "native_covariate": 950})

    def audit_lengths(self):
        # Independent meridian-arc oracle, computed with 60-digit mpmath from
        # WGS84 ellipsoid a=6378137, f=1/298.257223563. Production uses native
        # GeographicLib through DuckDB and never this developer-only formula.
        import mpmath as mp
        mp.mp.dps = 60
        a, f = mp.mpf(6378137), 1/mp.mpf("298.257223563")
        e2 = f*(2-f)
        phi = mp.radians(-27)
        def length(q):
            return mp.quad(lambda t: a*(1-e2)/(1-e2*mp.sin(t)**2)**mp.mpf("1.5"), [phi, q])
        latitude = lambda metres: mp.degrees(mp.findroot(lambda q:length(q)-metres, (phi,phi+mp.mpf("0.001"))))
        mid, end = latitude(120), latitude(200)
        save(self.work / "sources" / "audit-meridian-reference.json", {"precision_digits":60,"ellipsoid":{"a":str(a),"f":str(f)},"start_latitude":"-27","mid_latitude":str(mid),"end_latitude":str(end),"expected_lengths_m":[120,80,200],"formula":"Integral a(1-e2)/(1-e2 sin(phi)^2)^(3/2) dphi; independent of production GeographicLib"})
        boundary = self.geometry("POLYGON((149.99 -27.01,150.01 -27.01,150.01 -26.99,149.99 -26.99,149.99 -27.01))", source="EPSG:7844", multi=True)
        area = copy.deepcopy(self.base["tables"]["area"]["rows"][0])
        area.update(area_type="SA2", area_code="AUDIT", geography_version="ASGS2021", geometry=boundary, valid_from="2021-07-01", valid_to=None)
        area_dep, _ = self.canonical("synthetic_audit_area", "area", [area])
        rows=[]
        for i,(start,finish) in enumerate([(-27,mid),(mid,end)]):
            row=copy.deepcopy(self.obs_template[0])
            row.update(observation_id=f"segment-{i}",source_record_id=f"segment-{i}",metric_support_id=f"surveyed-segment-{i}",
                       evidence_kind="road_segment",statistic_kind="none",joint_support="not_applicable",setting="in_vehicle",
                       observed_start="2025-02-01T00:00:00Z",observed_end="2025-02-01T00:00:01Z",captured_at="2025-02-01T00:00:00Z",
                       geometry=self.geometry(f"LINESTRING(150 {start},150 {finish})",source="EPSG:7844"),
                       upload_mbps=None,upload_status="not_collected",source_upload_metric=None,source_upload_unit=None,
                       rtt_ms=None,rtt_status="not_collected",source_rtt_metric=None,source_rtt_unit=None,latency_context="not_applicable",
                       n_tests=None,n_tests_status="not_applicable",n_devices=None,n_devices_status="not_applicable",n_independent_units=None,n_independent_units_status="unknown",cluster_id=None)
            rows.append(row)
        dep, src=self.canonical("synthetic_audit_segments","connectivity_observation",rows,[area_dep])
        categories=[{"source_release_id":src,"source_record_id":r["source_record_id"],"metric_support_id":r["metric_support_id"],"category":["nonaligned","aligned"][i]} for i,r in enumerate(rows)]
        mapping=self.source("synthetic_audit_categories",categories,"audit_categories")
        job=self.job(src,dep,"road_segment",["audit_nonalignment_length"],coverage=False)
        job["assets"].append(mapping)
        absent={"threshold":None,"comparison":None,"evidence_status":"not_applicable"}
        job["parameters"].update(area_codes=["AUDIT"],setting="in_vehicle",uncertainty={"method":"none"},scenarios=[{"threshold_scenario":{"scenario_id":"audit-source-categories","upload":absent,"latency":absent,"latency_measure":None,"latency_context":None,"interpretation":"not_applicable"},"max_time_gap_days":90}])
        out,_=self.run("audit-metres",job)
        row,=self.discrepancy(out)
        close(row["value"],120,0.001)
        close(row["evaluated_denominator"],200,0.001)
        close(row["unknown_denominator"],0,0.001)
        self.verify(out)
        self.record("audit_independent_geodesic_length_oracle",{"nonaligned_m":120,"aligned_m":80,"total_m":200,"tolerance_m":0.001,"category_receipt":mapping["receipt"]["sha256"]})
        unknown=copy.deepcopy(job)
        unknown_categories=copy.deepcopy(categories)
        unknown_categories[1]["category"]="unknown"
        unknown["assets"]=[self.source("unknown_audit_category",unknown_categories,"audit_categories")]
        out,_=self.run("audit-unknown-length",unknown)
        r,=self.discrepancy(out)
        close(r["evaluated_denominator"],120,0.001)
        close(r["unknown_denominator"],80,0.001)
        close(r["total_denominator"],200,0.001)
        self.record("audit_unknown_length_is_retained",{"evaluated_m":120,"unknown_m":80,"total_m":200})
        missing=copy.deepcopy(job)
        missing["assets"]=[self.source("missing_audit_category",categories[:1],"audit_categories")]
        self.run("audit-missing-category",missing,error="missing audit category")
        duplicate=copy.deepcopy(job)
        duplicate["assets"]=[self.source("duplicate_audit_category",categories+[categories[0]],"audit_categories")]
        self.run("audit-duplicate-category",duplicate,error="duplicate/conflicting audit category")

    def empirical(self, input_bundle, context_bundle, protocol_path):
        protocol = read(protocol_path)
        expected_protocol = "0d7714739e03e8360613bf0bdac9f9e7b24b1180b9c060ade2e1aa50ac1f328f"
        assert sha(protocol_path) == expected_protocol, "Frozen protocol bytes changed"
        assert len(protocol["scenarios"]) == 6 and protocol["uncertainty"]["minimum_independent_units"] == 20
        source = read(input_bundle)
        observations = source["tables"]["connectivity_observation"]["rows"]
        assert len(observations) == 11 and len({r["source_release_id"] for r in observations}) == 1
        source_id = observations[0]["source_release_id"]
        receipt = next(r for r in source["tables"]["source_release"]["rows"] if r["source_release_id"] == source_id)
        assert receipt["sha256"] == protocol["source"]["raw_sha256"]
        assert receipt["terms_sha256"] == protocol["source"]["terms_sha256"]
        for r in observations:
            assert r["rtt_ms"] is None and r["rtt_status"] == "unknown"
            assert all(r[k] is None for k in ["operator_id","host_network_id","brand_id","footprint_id","technology"])
        save(self.work / "sources" / "analysis-protocol.json", protocol)
        # Preserve byte-exact hash as well as the parsed copy for human review.
        shutil.copy2(protocol_path, self.work / "sources" / "analysis-protocol-frozen.json")
        network={k:None for k in ["operator_id","host_network_id","brand_id","footprint_id","network_sharing_group","technology","technology_mode"]}
        network["scope"]="network_agnostic"
        p={"analysis_protocol_sha256":expected_protocol,"observation_source_release_id":source_id,"evidence_kind":"tile_aggregate",
           "area_type":"SA2","geography_version":"ASGS2021","area_codes":["306011138"],"observed_start":START,"observed_end":END,
           "setting":"unknown","network":network,"metrics":["mean_tile_threshold_flag"],"scenarios":copy.deepcopy(protocol["scenarios"]),
           "minimum_independent_units":20,"uncertainty":{"method":"none"},"mmm_version":"MMM2023","irsd_version":"SEIFA2021",
           "irsd_classification_id":"IRSD_NATIONAL_DECILE","context_covariates":[{"variable_id":"irsd_score","reference_period":"2021-08-10","definition_version":"ABS_SEIFA_IRSD_2021","stratum_id":"all"}]}
        assert p["scenarios"] == protocol["scenarios"]
        job={"operation":"coverage-compare","assets":[],"parameters":p,"dependencies":[{"path":str(path.resolve()),"sha256":sha(path)} for path in [input_bundle,context_bundle]]}
        out,diagnostics=self.run("public-ookla-brinsmead",job)
        rows=self.discrepancy(out)
        assert len(rows)==66
        original={r["metric_support_id"]:r for r in observations}
        groups=[]
        for declared in protocol["scenarios"]:
            scenario_id=declared["threshold_scenario"]["scenario_id"]
            selected=[r for r in rows if r["threshold_scenario"]["scenario_id"]==scenario_id]
            assert len(selected)==11
            assert {r["metric_support_id"] for r in selected}==set(original)
            for r in selected:
                assert r["geometry"]==original[r["metric_support_id"]]["geometry"]
                assert r["threshold_scenario"]==declared["threshold_scenario"]
                assert r["network_scope"]=="network_agnostic" and r["coverage_source_release_id"] is None
                assert r["n_independent_units"] is None and r["uncertainty_status"]=="unavailable"
                assert r["total_denominator"]==1 and r["metric_id"]=="mean_tile_threshold_flag"
                assert "MMM:MMM2023=unknown" in r["stratum_id"] and "IRSD_NATIONAL_DECILE:SEIFA2021=8" in r["stratum_id"]
            groups.append({"scenario_id":scenario_id,"failing_tile_means":sum(r["value"]==1 for r in selected),"passing_tile_means":sum(r["value"]==0 for r in selected),"unknown_tile_means":sum(r["value"] is None for r in selected)})
        assert groups[0]["unknown_tile_means"]==11
        by_id={g["scenario_id"]:g for g in groups}
        assert by_id["published-mean-upload2-source-latency100"]["failing_tile_means"] <= by_id["published-mean-upload5-source-latency100"]["failing_tile_means"] <= by_id["published-mean-upload10-source-latency100"]["failing_tile_means"]
        assert by_id["published-mean-upload5-source-latency150"]["failing_tile_means"] <= by_id["published-mean-upload5-source-latency100"]["failing_tile_means"] <= by_id["published-mean-upload5-source-latency50"]["failing_tile_means"]
        for group in diagnostics["groups"]:
            assert group["eligible_observations"]==11 and sum(group["exclusion_counts"].values())==0
            assert next(c for c in group["native_context"] if c.get("classification_id")=="MMM")["rows"]==[]
            score=next(c for c in group["native_context"] if c.get("variable_id")=="irsd_score")
            close(score["rows"][0]["value"],1059.603666,1e-6)
            assert 0 < group["observation_coverage"]["fraction"] <= 1
        content=self.verify(out)
        repeated,_=self.run("public-ookla-brinsmead-replay",job)
        assert self.verify(repeated)==content and self.discrepancy(repeated)==rows
        self.record("six_frozen_real_scenarios_original_support",{"protocol_sha256":expected_protocol,"rows":66,"native_tiles":11,"groups":groups,"original_geometries_unchanged":True,"baseline_rtt_all_unknown":True})
        self.record("real_native_context_and_coverage",{"mmm_at_sa2":"unavailable","irsd_national_decile":8,"irsd_score":1059.603666,"population_screening":"unavailable: complete Mesh Block support not admitted","reporting_area_observation_coverage":diagnostics["groups"][0]["observation_coverage"]})
        self.record("real_repeat_and_manifest_provenance",{"content_sha256":content,"output":str(out),"source_sha256":receipt["sha256"],"terms_sha256":receipt["terms_sha256"],"no_carrier_or_individual_failure_estimate":True})
        save(self.work / "public-summary.json",{"groups":groups,"output":str(out),"protocol_sha256":expected_protocol,"content_sha256":content,
             "limits":["The source's avg_lat_ms is not established to be RTT; baseline unknown is retained.","Each flag describes two marginal tile means, not individual success or clinical suitability.","No carrier or technology is assigned; no sampling interval is fabricated.","IRSD is native SA2 context; MMM is unavailable at that exact area.","No population score is emitted from an incomplete Mesh Block sample."]})

    def finish(self):
        summary = {"status": "passed", "binary_sha256": sha(self.binary), "runtime_sha256": sha(self.runtime),
                   "case_count": len(self.results), "cases": self.results,
                   "scope": "Actual-CLI comparison, native support, method and provenance qualification; no national or clinical inference."}
        save(self.work / "qualification.json", summary)
        return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--real-input", type=Path)
    parser.add_argument("--context-input", type=Path)
    parser.add_argument("--protocol", type=Path)
    args = parser.parse_args()
    q = Qualification(args.binary, args.runtime, args.work_dir)
    if args.real_input:
        assert args.context_input and args.protocol, "Real qualification requires context and frozen protocol"
        q.empirical(args.real_input,args.context_input,args.protocol)
    else:
        q.synthetic()
    print(json.dumps(q.finish()), flush=True)


if __name__ == "__main__":
    main()
