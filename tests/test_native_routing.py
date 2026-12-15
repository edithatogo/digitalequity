#!/usr/bin/env python3
"""Native PR-9 acceptance. Requires a built dhe and pinned local runtime.

No network, downloader, Python routing library, or timing approximation is used.
Run from any directory; the CLI's working directory is the repository root.
The executable is frozen for this run so concurrent builds cannot change it.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/foundation/routing"
CONFIG: argparse.Namespace


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: pathlib.Path):
    return json.loads(path.read_text())


def dump(path: pathlib.Path, value) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n")


def rows(bundle, table):
    return bundle["tables"][table]["rows"]


class NativeRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = CONFIG.work_dir.resolve()
        cls.work.mkdir(parents=True, exist_ok=True)
        cls.binary = cls.work / "dhe-frozen"
        shutil.copy2(CONFIG.binary.resolve(), cls.binary)
        cls.executable_sha256 = sha(cls.binary)
        assets = load(FIXTURE / "receipts.json")["assets"]
        for asset in assets:
            asset["path"] = str(FIXTURE / asset["path"])
            asset["terms_path"] = str(FIXTURE / asset["terms_path"])
        operations = [
            {"source_crs": source, "target_crs": target,
             "operation_id": "PROJ CRS-to-CRS automatic selection; WGS84 ensemble, coordinate epoch unspecified",
             "accuracy_m": None, "accuracy_m_status": "unknown", "grid_files": [], "axis_order": "xy"}
            for source, target in [("EPSG:4326", "EPSG:7844"), ("EPSG:7844", "EPSG:4326")]
        ]
        dependency = FIXTURE / "facilities.bundle.json"
        cls.base_job = {
            "operation": "route", "assets": assets,
            "parameters": {"profile_model": "synthetic_duration_v1", "scenario_id": "baseline",
                           "max_snap_distance_m": 100, "closed_way_ids": [], "crs_operations": operations},
            "dependencies": [{"path": str(dependency), "sha256": sha(dependency)}],
        }
        cls.result, cls.output = cls.invoke("baseline", cls.base_job)
        cls.bundle = load(cls.output / "bundle.json")
        cls.manifest = load(cls.output / "manifest.json")

    @classmethod
    def invoke(cls, name, job, expected_success=True):
        path = cls.work / f"{name}.job.json"
        output = cls.work / f"{name}.output"
        dump(path, job)
        process = subprocess.run(
            [str(cls.binary), "--runtime", str(CONFIG.runtime.resolve()), "--offline", "route", "table",
             "--job", str(path), "--output", str(output)],
            cwd=ROOT, text=True, capture_output=True, timeout=180,
        )
        (cls.work / f"{name}.stdout.json").write_text(process.stdout)
        (cls.work / f"{name}.stderr.txt").write_text(process.stderr)
        try:
            result = json.loads(process.stdout if process.stdout.strip() else process.stderr)
        except json.JSONDecodeError:
            raise AssertionError(f"CLI emitted invalid JSON ({name}): {process.stdout!r} {process.stderr!r}")
        if expected_success:
            if process.returncode or result.get("status") != "passed":
                raise AssertionError(f"Native route {name} failed: {result}; stderr={process.stderr}")
        elif process.returncode == 0 or result.get("status") != "failed":
            raise AssertionError(f"Native route {name} unexpectedly passed: {result}")
        return result, output

    @staticmethod
    def route(bundle, origin, facility):
        found = [r for r in rows(bundle, "route_time") if r["origin_id"] == origin and r["facility_id"] == facility]
        if len(found) != 1:
            raise AssertionError(f"Expected one route for {origin}/{facility}, got {len(found)}")
        return found[0]

    def test_fixed_answers_and_null_statuses(self):
        expected = load(FIXTURE / "expectations.json")
        for key, case in expected["baseline"].items():
            origin, facility = key.split(":", 1)
            actual = self.route(self.bundle, origin, facility)
            self.assertEqual(actual["route_status"], case["route_status"])
            if case["duration_s"] is None:
                self.assertIsNone(actual["duration_s"])
                self.assertIsNone(actual["distance_m"])
            else:
                self.assertAlmostEqual(actual["duration_s"], case["duration_s"], delta=expected["duration_absolute_tolerance_s"])
            status = {"reachable": "estimated", "unreachable": "not_applicable", "unknown": "unknown"}[case["route_status"]]
            self.assertEqual(actual["duration_s_status"], status)
            self.assertEqual(actual["distance_m_status"], status)
            self.assertIsNone(actual["geometry"])
        rejected = self.route(self.bundle, "excessive_snap", "ROUTING-MAIN")
        self.assertGreater(rejected["origin_snap_distance_m"], 100)
        self.assertEqual(len(rows(self.bundle, "route_time")), 18)

    def test_directed_inventory_and_profile_admission(self):
        roads = rows(self.bundle, "road_edge")
        self.assertEqual(len(roads), 15)
        self.assertFalse(any(r["osm_way_id"] == "999" for r in roads))
        single = [r for r in roads if r["osm_way_id"] == "105"]
        self.assertEqual([(r["from_node"], r["to_node"]) for r in single], [("3", "5")])
        for r in roads:
            self.assertGreater(r["length_m"], 900)
            self.assertLess(r["length_m"], 1600)
            self.assertEqual(r["duration_s_status"], "estimated")
            self.assertEqual(r["access_class"], "fixture_profile_admitted")
        self.assertEqual(self.result["diagnostics"]["restriction_relations_retained"], 1)

    def test_graph_profile_input_and_evidence_receipts(self):
        diagnostics = self.result["diagnostics"]
        self.assertEqual(diagnostics["transport"], "native_node_addon_no_sockets")
        self.assertEqual(diagnostics["algorithm"], "MLD")
        self.assertFalse(diagnostics["fallback_speed_used"])
        for item in diagnostics["graph_files"] + diagnostics["profile_files"] + [diagnostics["evidence"]]:
            self.assertEqual(sha(self.output / item["path"]), item["sha256"])
        self.assertEqual(sha(self.output / "native_graph/scenario.lua"), diagnostics["generated_profile_sha256"])
        self.assertEqual(diagnostics["source_osm_sha256"], sha(FIXTURE / "network.osm"))
        self.assertEqual(diagnostics["base_profile_sha256"], sha(FIXTURE / "synthetic-car.lua"))
        self.assertEqual(self.manifest["parameters"]["executable_sha256"], self.executable_sha256)
        self.assertEqual(self.manifest["network_mode"], "offline")
        self.assertIn("seccomp", self.manifest["parameters"]["offline_enforcement"])
        self.assertEqual(len(self.manifest["source_licence_report"]), 4)
        self.assertTrue(all(x["reuse_status"] == "permitted" for x in self.manifest["source_licence_report"]))
        evidence = load(self.output / "routing-evidence.json")
        self.assertEqual(evidence["table"]["durations"][3][2], 1500)
        self.assertTrue(all(r["geometry"] is None for r in rows(self.bundle, "route_time")))

    def test_repeated_run_has_identical_identity_and_content(self):
        result, _ = self.invoke("repeat", self.base_job)
        self.assertEqual(result["run_id"], self.result["run_id"])
        for field in ["graph_version", "profile_hash", "closure_set_hash"]:
            self.assertEqual(result["diagnostics"][field], self.result["diagnostics"][field])
        left = {x["table"]: x["content_sha256"] for x in self.result["outputs"]}
        right = {x["table"]: x["content_sha256"] for x in result["outputs"]}
        self.assertEqual(left, right)

    def test_closure_changes_native_shortest_duration(self):
        job = copy.deepcopy(self.base_job)
        job["parameters"].update(scenario_id="closed_way_102", closed_way_ids=["102"])
        result, output = self.invoke("closure", job)
        bundle = load(output / "bundle.json")
        route = self.route(bundle, "main_origin", "ROUTING-MAIN")
        self.assertEqual(route["route_status"], "reachable")
        self.assertAlmostEqual(route["duration_s"], 2400, delta=0.1)
        self.assertEqual(len(rows(bundle, "road_edge")), 13)
        self.assertFalse(any(r["osm_way_id"] == "102" for r in rows(bundle, "road_edge")))
        for field in ["graph_version", "profile_hash", "closure_set_hash"]:
            self.assertNotEqual(result["diagnostics"][field], self.result["diagnostics"][field])

    def test_native_restriction_and_oneway_are_effective(self):
        job = copy.deepcopy(self.base_job)
        original = (FIXTURE / "network.osm").read_text()
        text = re.sub(r"\s*<relation id=\"201\".*?</relation>", "", original, flags=re.S)
        text = text.replace('<tag k="oneway" v="yes"/>', '', 1)
        self.assertNotEqual(text, original)
        path = self.work / "relaxed.osm"
        path.write_text(text)
        asset = next(a for a in job["assets"] if a["role"] == "osm")
        asset["path"] = str(path)
        asset["receipt"].update(sha256=sha(path), source_release_id="routing_osm_relaxed_synthetic_v1", asset_uri=str(path))
        job["parameters"]["scenario_id"] = "relaxed_native_rules"
        _, output = self.invoke("relaxed", job)
        bundle = load(output / "bundle.json")
        self.assertAlmostEqual(self.route(bundle, "turn_origin", "ROUTING-TURN")["duration_s"], 600, delta=0.1)
        self.assertAlmostEqual(self.route(bundle, "oneway_midpoint", "ROUTING-MAIN")["duration_s"], 150, delta=0.1)

    def test_undeclared_ambient_profile_helper_is_not_loaded(self):
        directory = self.work / "ambient-profile"
        (directory / "lib").mkdir(parents=True)
        helper_path = directory / "lib/needed.lua"
        helper_path.write_text("return true\n")
        profile_path = directory / "car.lua"
        profile_path.write_text('require("lib/needed")\n' + (FIXTURE / "synthetic-car.lua").read_text())
        job = copy.deepcopy(self.base_job)
        profile = next(a for a in job["assets"] if a["role"] == "profile")
        profile["path"] = str(profile_path)
        profile["receipt"].update(sha256=sha(profile_path), source_release_id="routing_profile_helper_synthetic_v1", asset_uri=str(profile_path))
        job["parameters"]["profile_model"] = "external_car"
        failed, _ = self.invoke("missing-helper", job, expected_success=False)
        self.assertIn("lib/needed", failed["error"])
        self.assertIn("not found", failed["error"])
        helper = copy.deepcopy(profile)
        helper.update(role="profile_helper_needed", path=str(helper_path))
        helper["receipt"].update(sha256=sha(helper_path), source_release_id="routing_profile_needed_synthetic_v1", asset_uri=str(helper_path))
        job["assets"].append(helper)
        result, output = self.invoke("declared-helper", job)
        bundle = load(output / "bundle.json")
        self.assertAlmostEqual(self.route(bundle, "main_origin", "ROUTING-MAIN")["duration_s"], 1200, delta=0.1)
        self.assertTrue(all(r["duration_s"] is None and r["duration_s_status"] == "unknown" for r in rows(bundle, "road_edge")))
        self.assertEqual(len(result["diagnostics"]["profile_files"]), 2)
        self.assertIn("native_graph/profile/lib/needed.lua", [x["path"] for x in result["diagnostics"]["profile_files"]])

    def test_source_tamper_and_invalid_closure_fail(self):
        job = copy.deepcopy(self.base_job)
        job["assets"][0]["receipt"]["sha256"] = "0" * 64
        failed, _ = self.invoke("tampered-source", job, expected_success=False)
        self.assertIn("source checksum mismatch", failed["error"])
        job = copy.deepcopy(self.base_job)
        job["parameters"]["closed_way_ids"] = ["404"]
        failed, _ = self.invoke("missing-closure", job, expected_success=False)
        self.assertIn("absent OSM way", failed["error"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=pathlib.Path, default=ROOT / "target/debug/dhe")
    parser.add_argument("--runtime", type=pathlib.Path, default=ROOT / "runtime.local.json")
    parser.add_argument("--work-dir", type=pathlib.Path)
    CONFIG, unittest_args = parser.parse_known_args()
    if CONFIG.work_dir is None:
        CONFIG.work_dir = pathlib.Path(tempfile.mkdtemp(prefix="dhe-routing-acceptance-"))
    program = unittest.main(argv=[sys.argv[0], *unittest_args], exit=False, verbosity=2)
    summary = {"status": "passed" if program.result.wasSuccessful() else "failed",
               "tests_run": program.result.testsRun, "failures": len(program.result.failures),
               "errors": len(program.result.errors), "work_dir": str(CONFIG.work_dir),
               "scope": "actual offline native OSRM + Rust CLI + physical canonical outputs"}
    dump(CONFIG.work_dir / "acceptance-summary.json", summary)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if program.result.wasSuccessful() else 1)
