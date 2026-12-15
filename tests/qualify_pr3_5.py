#!/usr/bin/env python3
"""Development-only PR3–5 qualification against the actual Rust/native CLI.

No source acquisition, analytical engine, or production Python dependency.
Every job output is immutable and kept under the explicitly supplied directory.
"""
from __future__ import annotations
import argparse
import copy
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures/foundation"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def near(actual, expected, tolerance=1e-8):
    assert abs(actual - expected) <= tolerance, (actual, expected, tolerance)


class Qualification:
    def __init__(self, binary, runtime, output, through_pr=5):
        self.runtime = runtime.resolve()
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        # Other developers may rebuild target/debug during a long native check.
        # Execute one frozen binary, so all evidence names the same code bytes.
        self.binary = self.output / "qualified-dhe"
        shutil.copy2(binary.resolve(), self.binary)
        (self.output / "jobs").mkdir()
        self.results = []
        self.through_pr = through_pr

    def record(self, name, detail):
        value = {"case": name, "status": "passed", "detail": detail}
        self.results.append(value)
        print(json.dumps(value), flush=True)

    def template(self, family, name, dependencies=()):
        path = FIXTURES / family / f"job-{name}.json"
        value = read(path)
        for asset in value["assets"]:
            for field in ("path", "terms_path"):
                asset[field] = str((path.parent / asset[field]).resolve())
        value["dependencies"] = [{"path": str(p / "bundle.json"), "sha256": sha(p / "bundle.json")} for p in dependencies]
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
            self.record(name, {"rejected": error})
            return None
        assert result.returncode == 0, (name, result.stderr)
        report = json.loads(result.stdout)
        assert report["status"] == "passed"
        return output

    def rows(self, output, table):
        return read(output / "bundle.json")["tables"][table]["rows"]

    def mutated_asset(self, name, job, data):
        result = copy.deepcopy(job)
        path = self.output / "jobs" / f"{name}-asset.json"
        save(path, data)
        result["assets"][0]["path"] = str(path)
        result["assets"][0]["receipt"]["sha256"] = sha(path)
        result["assets"][0]["receipt"]["source_release_id"] = "synthetic_" + name
        return result

    def native_reference(self):
        config = read(self.runtime)
        reference = read(ROOT / "fixtures/contracts/spatial-reference.json")
        extension = config["spatial"]["path"].replace("'", "''")
        sql = f"SET autoinstall_known_extensions=false; SET autoload_known_extensions=false; LOAD '{extension}'; "
        cases = reference["coordinate_cases"]
        selects = []
        for case in cases:
            x, y = case["source_xy"]
            selects.append(f"SELECT '{case['case_id']}' AS id, ST_X(g) AS x, ST_Y(g) AS y FROM (SELECT ST_Transform(ST_Point({x},{y}), 'EPSG:7844','EPSG:9473',always_xy := true) AS g)")
        env = dict(os.environ, PROJ_NETWORK="OFF", TZ="UTC")
        cmd = [config["tools"]["duckdb"]["path"], "-no-init", "-json"]
        result = subprocess.run(cmd, input=sql + " UNION ALL ".join(selects) + ";", text=True, capture_output=True, check=True, env=env)
        actual = {r["id"]: r for r in json.loads(result.stdout)}
        for case in cases:
            x, y = case["expected_target_xy"]
            near(actual[case["case_id"]]["x"], x, 0.001)
            near(actual[case["case_id"]]["y"], y, 0.001)
        # The same frozen independent expectations qualify GDAL's separate PROJ.
        point_file = self.output / "jobs/control-points.geojson"
        save(point_file, {"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::7844"}},
                          "features": [{"type": "Feature", "properties": {"id": c["case_id"]}, "geometry": {"type": "Point", "coordinates": c["source_xy"]}} for c in cases]})
        command = [config["tools"]["ogr2ogr"]["path"], "-f", "CSV", "/vsistdout/", str(point_file), "-t_srs", "EPSG:9473", "-lco", "GEOMETRY=AS_XY"]
        transformed = subprocess.run(command, text=True, capture_output=True, check=True, env=env)
        gdal = {r["id"]: r for r in csv.DictReader(io.StringIO(transformed.stdout))}
        for case in cases:
            x, y = case["expected_target_xy"]
            near(float(gdal[case["case_id"]]["X"]), x, 0.001)
            near(float(gdal[case["case_id"]]["Y"]), y, 0.001)
        for case in reference["projected_area_cases"]:
            query = sql + f"SELECT ST_Area(ST_GeomFromText('{case['wkt']}')) AS area;"
            actual_area = json.loads(subprocess.run(cmd, input=query, text=True, capture_output=True, check=True, env=env).stdout)[0]["area"]
            near(actual_area, case["expected_area_m2"], case["absolute_tolerance_m2"])
        self.record("independent_coordinate_and_area_controls", {"coordinate_cases_per_engine": len(cases), "area_cases": len(reference["projected_area_cases"]), "tolerance_m": 0.001, "gdal_proj": config["proj_version"], "duckdb_proj": config["duckdb_proj_version"]})

    def qualify(self):
        self.native_reference()
        mbjob = self.template("geography", "mb2021")
        mb = self.run("mb-boundaries", mbjob)
        area = {r["area_code"]: r for r in self.rows(mb, "area")}
        assert set(area) == {"00123", "zero", "island", "unmapped", "nonspatial"}
        assert area["nonspatial"]["geometry"] is None and not area["nonspatial"]["is_spatial"]
        assert area["00123"]["geometry"].startswith("0106000000")
        self.record("text_codes_and_nonspatial_support", {"leading_zero_code": "00123", "nonspatial_geometry": None})
        rerun = self.run("mb-boundaries-repeat", mbjob)
        a = read(mb / "manifest.json")["outputs"][0]["content_sha256"]
        b = read(rerun / "manifest.json")["outputs"][0]["content_sha256"]
        assert a == b
        self.record("identical_native_content_hash", a)
        self.run("invalid-ring-rejected", self.template("geography", "invalid"), "boundary quarantine")
        changed = copy.deepcopy(mbjob)
        changed["assets"][0]["receipt"]["source_crs"] = "EPSG:7844"
        self.run("crs-mismatch-rejected", changed, "source CRS differs")
        targets = self.run("target-boundaries", self.template("geography", "sa12026"))
        cross = {"operation": "crosswalk", "assets": [], "parameters": {
            "source_area_type": "MB", "source_geography_version": "ASGS2021", "source_codes": ["00123", "zero", "island", "unmapped", "nonspatial"],
            "target_area_type": "SA1", "target_geography_version": "ASGS2026", "target_codes": ["A", "B", "Z", "SLIVER", "REST"],
            "reference_period": "2021-07-01/2026-07-01", "period_type": "interval", "date_precision": "year", "verify_candidates": True},
            "dependencies": [{"path": str(p / "bundle.json"), "sha256": sha(p / "bundle.json")} for p in (mb, targets)]}
        split = self.run("crosswalk-split", cross)
        links = {(r["source_area_code"], r["target_area_code"]): r for r in self.rows(split, "area_crosswalk")}
        near(links["00123", "A"]["weight"], 0.25)
        near(links["00123", "B"]["weight"], 0.75)
        near(links["island", "SLIVER"]["weight"], 0.00005)
        diagnostic = read(split / "manifest.json")["parameters"]["adapter_diagnostics"]
        assert diagnostic["all_pairs_checked"]
        assert diagnostic["unmapped_source_support"] == [{"source_area_code": "unmapped", "uncovered_weight": 1.0, "status": "unmapped"}]
        assert diagnostic["nonspatial_support"][0]["area_code"] == "nonspatial"
        self.record("exact_crosswalk_and_conservative_candidates", {"split": [links["00123", "A"]["weight"], links["00123", "B"]["weight"]], "sliver": links["island", "SLIVER"]["weight"], "unmapped_residual": 1.0})
        residual_job = copy.deepcopy(cross)
        residual_job["parameters"].update(source_codes=["00123"], target_codes=["C90"])
        residual = self.run("crosswalk-residual", residual_job)
        row = self.rows(residual, "area_crosswalk")[0]
        near(row["weight"], 0.9); near(row["uncovered_weight"], 0.1)
        self.record("uncovered_mass_not_rescaled", {"weight": row["weight"], "residual": row["uncovered_weight"]})
        bad = copy.deepcopy(cross)
        bad["parameters"].update(source_codes=["00123"], target_codes=["O1", "O2"])
        self.run("overlap_cancelled_by_gap_rejected", bad, "target intersections overlap")
        bad = copy.deepcopy(cross)
        bad["parameters"]["source_geography_version"] = "ASGS2026"
        self.run("mixed_vintage_rejected", bad, "missing or mixed vintage")
        if self.through_pr == 3:
            self.finish(split)
            return
        mbcounts = self.run("mesh-block-counts", self.template("covariates", "mbcounts", (mb,)))
        pop = {r["area_code"]: r for r in self.rows(mbcounts, "population")}
        assert pop["00123"]["source_count"] == 100 and pop["zero"]["source_count"] == 0
        assert pop["island"]["source_count"] is None and pop["island"]["source_count_status"] == "suppressed"
        self.record("population_zero_and_suppression", {"usual_residents": 100, "zero": 0, "suppressed": None})
        alloc = {"operation": "abs-covariates", "assets": [], "parameters": {
            "dataset": "allocate_population", "geography_version": "ASGS2021", "source_area_type": "MB", "source_codes": ["00123", "zero"],
            "target_area_type": "SA1", "target_geography_version": "ASGS2026", "crosswalk_reference_period": cross["parameters"]["reference_period"]},
            "dependencies": [{"path": str(p / "bundle.json"), "sha256": sha(p / "bundle.json")} for p in (split, mbcounts)]}
        allocated = self.run("population-allocation", alloc)
        estimates = {r["area_code"]: r["population_estimate"] for r in self.rows(allocated, "population") if r["population_concept"] == "usual_resident_persons_area_allocated"}
        near(estimates["A"], 25.0, 1e-6); near(estimates["B"], 75.0, 1e-6); assert estimates["Z"] == 0.0
        self.record("population_conservation_and_zero_land", estimates)
        sa2 = self.run("sa2-boundaries", self.template("geography", "sa22021"))
        gcp = self.run("gcp-covariates", self.template("covariates", "gcp", (sa2,)))
        values = {(r["area_code"], r["variable_id"]): r for r in self.rows(gcp, "covariate")}
        near(values["00123", "age_65_plus_share"]["value"], 0.8)
        assert values["00123", "core_activity_assistance_count"]["value_status"] == "suppressed"
        assert values["00123", "assistance_not_stated_count"]["value"] == 20
        assert values["00123", "assistance_not_stated_count"]["value_status"] == "observed"
        assert values["zero", "age_65_plus_share"]["value"] is None
        assert values["zero", "age_65_plus_share"]["value_status"] == "not_applicable"
        assert values["00123", "age_65_plus_living_alone_share"]["denominator"] == 80
        near(values["00123", "age_65_plus_living_alone_share"]["value"], 0.25)
        self.record("covariate_denominators_and_missingness", {"80_of_100": 0.8, "not_stated_count": 20, "household_denominator": 80, "zero_rate": None})
        seifa = self.run("seifa-covariates", self.template("covariates", "seifa", (sa2,)))
        deciles = {(r["area_code"], r["classification_id"]): r["class_code"] for r in self.rows(seifa, "classification")}
        assert deciles["00123", "IRSD_NATIONAL_DECILE"] == "5"
        assert deciles["00123", "IRSD_STATE_DECILE"] == "6"
        assert deciles["zero", "IRSD_NATIONAL_DECILE"] == "__unknown__"
        self.record("national_state_deciles_and_excluded_area", {"national": 5, "state": 6, "excluded": "__unknown__"})
        bad = self.template("covariates", "seifa", (sa2,)); bad["parameters"]["geography_version"] = "ASGS2026"
        self.run("unverified_2026_covariates_rejected", bad, "no inferred 2026")
        if self.through_pr == 4:
            self.finish(allocated)
            return
        sa1 = self.run("sa1-boundaries", self.template("geography", "sa12021"))
        mmmjob = self.template("classification", "mmm", (sa1,))
        mmm = self.run("mmm-classification", mmmjob)
        assert {r["class_code"] for r in self.rows(mmm, "classification")} == set("1234567")
        self.record("mmm_all_seven_classes", {"classes": list("1234567"), "geography": "ASGS2021", "model": "MMM2023"})
        data = read(mmmjob["assets"][0]["path"]); data["features"][0]["attributes"]["MMM_CODE23"] = "8"
        self.run("mmm8-rejected", self.mutated_asset("mmm8", mmmjob, data), "MMM code must be 1..7")
        data = read(mmmjob["assets"][0]["path"]); data["exceededTransferLimit"] = True
        self.run("truncated-mmm-rejected", self.mutated_asset("truncated-mmm", mmmjob, data), "response is truncated")
        fractions = self.run("fractional-classifications", self.template("classification", "fractions", (sa2,)))
        for kind in ("PHN", "PHA"):
            assert sorted(r["assigned_weight"] for r in self.rows(fractions, "classification") if r["classification_id"] == kind) == [0.4, 0.6]
        self.record("nonnested_phn_pha_fractional_support", {"PHN": [0.4, 0.6], "PHA": [0.4, 0.6]})
        canonical_mmm = self.template("classification", "fractions", (sa2,))
        data = read(canonical_mmm["assets"][0]["path"])
        data[0].update(classification_id="MMM", classification_version="MMM2023", class_code="8")
        self.run("canonical-mmm8-rejected", self.mutated_asset("canonical-mmm8", canonical_mmm, data), "not one of")
        adiijob = self.template("classification", "adii", (sa2,))
        adii = self.run("adii-native-support", adiijob)
        assert self.rows(adii, "covariate")[0]["value"] == 65.5
        self.record("native_survey_estimate_retained", {"value": 65.5, "native_support": "SA2:ASGS2021"})
        data = read(adiijob["assets"][0]["path"]); data[0]["area_type"] = "SA1"
        self.run("adii-disaggregation-rejected", self.mutated_asset("adii-sa1", adiijob, data), "change the source's native geographic support")
        bad = self.mutated_asset("adii-relabel", adiijob, data); bad["parameters"]["native_area_type"] = "SA1"
        self.run("adii-caller-relabel-rejected", bad, "caller relabelling is prohibited")
        bad = copy.deepcopy(adiijob); bad["assets"][0]["receipt"].update(analysis_eligibility="ineligible", reuse_status="prohibited")
        self.run("licence-blocked-file-rejected", bad, "does not permit analysis")
        self.finish(allocated)

    def finish(self, output):
        # Verify actual source, terms, dependency and physical output hashes through
        # the public CLI, after the arithmetic/CRS assertions above.
        checked = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify", "--input", str(output / "manifest.json")], cwd=ROOT, text=True, capture_output=True)
        assert checked.returncode == 0, checked.stderr
        self.record("physical_output_and_manifest_verification", json.loads(checked.stdout)["status"])
        save(self.output / "qualification.json", {"status": "passed", "scope": f"synthetic native PR3 through PR{self.through_pr} qualification", "binary_sha256": sha(self.binary), "runtime_sha256": sha(self.runtime), "cases": self.results})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=ROOT / "target/debug/dhe")
    parser.add_argument("--runtime", type=Path, default=ROOT / "runtime.local.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--through-pr", type=int, choices=(3, 4, 5), default=5)
    args = parser.parse_args()
    Qualification(args.binary, args.runtime, args.output, args.through_pr).qualify()
