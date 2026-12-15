#!/usr/bin/env python3
"""Independent, bounded native qualification of corridor analysis.

Python authors synthetic sources and checks fixed answers. All intersections,
matching, metric geometry, aggregation and routing execute in the Rust CLI and
its pinned native engines. No public acquisition or publication occurs here.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from qualify_care_access import Qualification as SharedQualification, ROOT, read, save, sha, literal, close

FIXTURE = ROOT / "fixtures/corridor"
GRAPH = "SYN-CORRIDOR-G1"
PROFILE = "b" * 64
FACILITY = "FAC-SYN-ED"
VERSION = "analysis-v1"
WINDOW_START = "2026-07-01T00:00:00Z"
WINDOW_END = "2026-08-01T00:00:00Z"


def metric_projection(rows):
    """Scientific permutation oracle; changed source/run identities stay separate."""
    exclude = {"corridor_id", "run_id", "source_release_id", "crash_source_release_ids",
               "coverage_release_set_id", "facility_receipt_id", "capability_receipt_id",
               "traffic_source_release_id", "scenario_id", "route_origin_id", "host_evidence",
               "ran_group_evidence", "matched_crash_refs"}
    projected = []
    for row in rows:
        item = {key: value for key, value in row.items() if key not in exclude}
        item["host_evidence"] = [{key: value for key, value in host.items() if key != "source_release_ids"}
                                 for host in row["host_evidence"]]
        item["ran_group_evidence"] = [{key: value for key, value in group.items() if key != "source_release_id"}
                                      for group in row["ran_group_evidence"]]
        item["matched_crash_refs"] = [{key: value for key, value in crash.items() if key != "source_release_id"}
                                       for crash in row["matched_crash_refs"]]
        projected.append(item)
    projected.sort(key=lambda row: (row["parent_edge_id"], row["segment_start_fraction"], row["geometry"]))
    return projected


class Qualification(SharedQualification):
    def __init__(self, binary, runtime, work, existing_binary=False):
        self.work = work.resolve()
        self.work.mkdir(parents=True, exist_ok=False)
        for directory in ("sources", "jobs", "failed-candidates"):
            (self.work / directory).mkdir()
        self.binary = binary.resolve() if existing_binary else self.work / "dhe-under-test"
        if not existing_binary:
            shutil.copy2(binary.resolve(), self.binary)
        self.binary_sha256 = sha(self.binary)
        self.runtime = runtime.resolve()
        self.config = read(self.runtime)
        self.base = read(ROOT / "fixtures/contracts/minimal.json")
        self.corridor = read(FIXTURE / "minimal.json")
        self.geometry_oracle = read(FIXTURE / "analysis-geodesic.json")
        self.adversarial_oracle = read(FIXTURE / "analysis-adversarial.json")
        self.results = []
        self.terms = self.work / "sources/terms.txt"
        self.terms.write_text("Project-authored synthetic corridor qualification inputs, CC0-1.0. No actual roads, crash sites, patients, carriers or emergency facilities.\n")

    def source(self, name, payload, role="table"):
        assert not (self.work / "sources" / (name + ".json")).exists(), name
        asset = super().source(name, payload, role)
        asset["receipt"].update(reference_period="2026-07", observed_start=WINDOW_START,
                                observed_end=WINDOW_END, period_type="month", date_precision="month",
                                limitations="Entirely authored synthetic corridor inputs; no real clinical, emergency-call, carrier-independence or route-accuracy claim.")
        if role in ("capability", "protocol", "traffic"):
            asset["receipt"]["source_crs"] = None
        return asset

    def run(self, name, job, error=None, alias=False):
        assert sha(self.binary) == self.binary_sha256, "Frozen executable changed during qualification"
        path = self.work / "jobs" / (name + ".json")
        assert not path.exists(), "Qualification jobs are immutable"
        save(path, job)
        output = self.work / name
        command = ["corridor", "analyse"] if alias else ["run"]
        proc = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", *command,
                               "--job", str(path), "--output", str(output)],
                              cwd=ROOT, capture_output=True, text=True)
        path.with_suffix(".stdout").write_text(proc.stdout)
        path.with_suffix(".stderr").write_text(proc.stderr)
        if error:
            assert proc.returncode != 0 and error in proc.stderr, (name, proc.returncode, proc.stderr)
            assert not output.exists(), "Rejected candidate published partial output"
            save(self.work / "failed-candidates" / (name + ".json"), {
                "status": "rejected", "command": command, "job_sha256": sha(path),
                "expected_error": error, "stderr": proc.stderr, "partial_output": False})
            self.record(name, {"expected_rejection": error, "no_partial_output": True})
            return None
        assert proc.returncode == 0, (name, proc.stderr)
        result = json.loads(proc.stdout)
        assert result["status"] == "passed", result
        return output, result["diagnostics"]

    def source_bundle(self, label, edit=None, reverse=False):
        """Self-contained authored source-only rows with terms in the exact bytes."""
        source_id = "analysis-" + label
        names = ("area", "facility", "road_edge", "coverage_domain", "coverage_prediction", "crash_event")
        tables = {name: copy.deepcopy(self.corridor["tables"][name]) for name in names}
        for table in tables.values():
            for row in table["rows"]:
                # Baseline and alternative MOCN maps are distinct authored
                # releases. Collapsing them would create duplicate domain keys.
                release = source_id + ("-mocn" if "mocn" in row["source_release_id"] else "")
                row.update(source_release_id=release, run_id=None)
        for facility in tables["facility"]["rows"]:
            facility.update(facility_version=VERSION, valid_from="2026-01-01", valid_to="2027-01-01")
            # Emergency eligibility is separate, documented synthetic evidence.
            facility.update(capability_code=None, capability_status="unknown")
        for crash in tables["crash_event"]["rows"]:
            crash.update(reference_period="2026-07", observed_start=WINDOW_START, observed_end=WINDOW_END,
                         fatalities_reporting_cutoff="2026-12-31", hospitalised_reporting_cutoff="2026-12-31")
            crash["source_time_fields"].update(year="2026", month="July", weekday=None, hour=None)
        if edit:
            edit(tables)
        if reverse:
            for table in tables.values():
                table["rows"].reverse()
        path = self.work / "sources" / (source_id + ".source.json")
        save(path, {"fixture_kind": "synthetic", "terms": self.terms.read_text(), "tables": tables,
                    "ran_evidence": "Synthetic RAN-SHARED-1 groups HOST-1 and HOST-2 in the MOCN variant only; independence of power/backhaul is not established."})
        receipt = copy.deepcopy(read(ROOT / "fixtures/foundation/runtime/job.json")["assets"][0]["receipt"])
        receipt.update(source_release_id=source_id, source_id=source_id, asset_uri=str(path),
                       sha256=sha(path), terms_sha256=sha(path), observed_start=WINDOW_START, observed_end=WINDOW_END,
                       reference_period="2026-07", period_type="month", date_precision="month",
                       native_geography="Authored synthetic corridor roads and areas", source_crs="EPSG:7844",
                       limitations="All objects and capability/RAN statements are synthetic qualification inputs. Original payload includes its CC0 terms.")
        release_ids = sorted({row["source_release_id"] for table in tables.values() for row in table["rows"]})
        tables["source_release"] = {"rows": [dict(receipt, source_release_id=release, source_id=release)
                                               for release in release_ids]}
        bundle = self.work / "sources" / (source_id + ".bundle.json")
        save(bundle, {"schema_version": "0.1.0", "bundle_kind": "canonical", "tables": tables})
        return {"source_id": source_id, "tables": tables,
                "source_dep": {"path": str(bundle), "sha256": sha(bundle)}}

    def cohort(self, label, edit=None, reverse=False, durations=(1200, 2700, None),
               source=None, route_scenario="baseline"):
        if source is not None:
            assert edit is None and not reverse, "shared cohort must retain identical source bytes"
            cohort = copy.deepcopy(source)
        else:
            cohort = self.source_bundle(label, edit, reverse)
        routes = []
        for road in cohort["tables"]["road_edge"]["rows"]:
            if road["edge_id"].endswith("REVERSE"):
                continue
            duration = dict(zip(("EDGE-A", "EDGE-B", "EDGE-C"), durations)).get(road["edge_id"], 2700)
            row = copy.deepcopy(self.base["tables"]["route_time"]["rows"][0])
            row.update(graph_version=GRAPH, profile_hash=PROFILE, scenario_id=route_scenario,
                       origin_id=road["edge_id"], facility_id=FACILITY, facility_version=VERSION,
                       duration_s=duration, duration_s_status="estimated" if duration is not None else "not_applicable",
                       distance_m=1000 if duration is not None else None,
                       distance_m_status="estimated" if duration is not None else "not_applicable",
                       route_status="reachable" if duration is not None else "unreachable",
                       origin_snap_distance_m=0, origin_snap_distance_m_status="estimated",
                       destination_snap_distance_m=0, destination_snap_distance_m_status="estimated",
                       closure_set_hash=None, geometry=None)
            routes.append(row)
        if reverse:
            routes.reverse()
        cohort["route_dep"] = self.canonical("analysis-" + label + "-routes", "route_time", routes, [cohort["source_dep"]])
        cohort["route_scenario"] = route_scenario
        return cohort

    def parameters(self, cohort, scenario):
        features = cohort["tables"]["coverage_prediction"]["rows"]
        selected = [row for row in features if "mocn" not in row["coverage_feature_id"]]
        return {"scenario_id": scenario, "metric_definition_version": "synthetic-corridor-v1",
                "crash_window_id": "synthetic-july-2026", "window_start": WINDOW_START, "window_end": WINDOW_END,
                "required_host_ids": ["HOST-1", "HOST-2", "HOST-3"],
                "required_service_type": "mobile_data", "required_technologies": ["4G"],
                "coverage_release_set_id": "synthetic-coverage-july-2026", "coverage_reference_date": "2026-07-01",
                "coverage_regime": "acma_2026", "coverage_inputs": self.coverage_inputs(selected),
                "ran_group_evidence": [], "capability_scenario_date": "2026-07-01",
                "required_capability_code": "emergency_department",
                "facility_versions": [{"facility_id": FACILITY, "facility_version": VERSION}],
                "facility_receipt_id": cohort["source_dep"]["sha256"],
                "road_selection": {"edge_ids": [row["edge_id"] for row in cohort["tables"]["road_edge"]["rows"]]},
                "sampling_spacing_m": 5000.0, "length_tolerance_m": 0.02, "crash_match_tolerance_m": 25.0,
                "crash_ambiguity_margin_m": 2.0, "matching_crs": "EPSG:7855", "context_radius_m": 100.0,
                "allowed_severity_classes": ["fatal", "hospitalisation"], "allow_provisional": True,
                "temporal_alignment": "synthetic_same_period",
                "route": {"mode": "constant_synthetic", "graph_version": GRAPH, "profile_hash": PROFILE,
                          "scenario_id": cohort["route_scenario"], "max_snap_distance_m": 100.0}}

    @staticmethod
    def coverage_inputs(rows):
        return [{"source_release_id": row["source_release_id"], "coverage_feature_id": row["coverage_feature_id"],
                 "state": "no_coverage" if row["standard_tier"] == "no_coverage" else "covered"} for row in rows]

    def protocol(self, name, parameters):
        return self.source(name, {"protocol_id": name, "created_at": "2026-06-01T00:00:00Z",
                                  "scope": "Authored software qualification; no prospective empirical preregistration claim.",
                                  "scenarios": [{"scenario_id": p["scenario_id"], "settings": p} for p in parameters]}, "protocol")

    def job(self, name, cohort, parameters=None, protocol=None, capability=None, traffic=None):
        p = parameters or self.parameters(cohort, name)
        cap = {"schema_version": "0.1.0", "facility_id": FACILITY, "facility_version": VERSION,
               "capability": "emergency_department", "capability_status": "documented",
               "capability_evidence_id": "SYNTHETIC-ED-DOCUMENTED-V1",
               "source_document_modified_at": "2026-06-01T00:00:00Z",
               "operational_valid_from": None, "operational_valid_to": None,
               "approved_use": "Synthetic emergency-service eligibility for software qualification only; no actual service or staffing claim."}
        if capability:
            cap.update(capability)
        assets = [self.source(name + "-capability", cap, "capability"),
                  protocol or self.protocol(name + "-protocol", [p])]
        if traffic is not None:
            assets.append(self.source(name + "-traffic", traffic, "traffic"))
        return {"operation": "corridor-analyse", "assets": assets,
                "dependencies": [cohort["source_dep"], cohort["route_dep"]], "parameters": p}

    def rows(self, output):
        return read(output / "bundle.json")["tables"]["corridor_risk"]["rows"]

    def verify(self, output):
        proc = subprocess.run([str(self.binary), "--runtime", str(self.runtime), "--offline", "manifest", "verify",
                               "--input", str(output / "manifest.json")], cwd=ROOT, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        manifest = read(output / "manifest.json")
        item = next(row for row in manifest["outputs"] if row["table"] == "corridor_risk")
        assert sha(output / item["path"]) == item["sha256"]
        path = literal(output / item["path"])
        assert self.native("SELECT type FROM parquet_schema(" + path + ") WHERE name='geometry';") == [{"type": "BYTE_ARRAY"}]
        metadata = self.native("SELECT decode(value) v FROM parquet_kv_metadata(" + path + ") WHERE decode(key)='geo';")
        geo = json.loads(metadata[0]["v"])["columns"]["geometry"]
        assert geo["crs"]["id"] == {"authority": "EPSG", "code": 7844} and geo["geometry_types"] == ["LineString"]
        lengths = self.native("SET geometry_always_xy=true; SELECT parent_edge_id,sum(ST_Length_Spheroid(geometry)) length_m FROM read_parquet(" + path + ") GROUP BY parent_edge_id;")
        for row in lengths:
            declared = sum(r["length_m"] for r in self.rows(output) if r["parent_edge_id"] == row["parent_edge_id"])
            close(row["length_m"], declared, .02)
        return item["content_sha256"]

    @staticmethod
    def summary(detail, expected):
        for field, value in expected.items():
            close(detail["summary"][field], value, .02 if field.endswith("length_m") or field == "length_m" else 1e-9)

    def synthetic(self):
        baseline = self.cohort("baseline")
        higher = self.cohort("sixty-five", durations=(1200, 3900, None),
                             source=baseline, route_scenario="sixty-five")
        p0 = self.parameters(baseline, "baseline")
        p65 = self.parameters(higher, "sixty-five")
        protocol = self.protocol("baseline-and-sensitivity-frozen", [p0, p65])
        job0 = self.job("baseline", baseline, p0, protocol)
        job65 = self.job("sixty-five", higher, p65, protocol)
        output, detail = self.run("baseline", job0, alias=True)
        self.summary(detail, {"length_m": 10000, "covered_length_m": 2000, "uncovered_length_m": 3000,
                              "unknown_length_m": 5000, "no_coverage_over_30min_length_m": 3000,
                              "no_coverage_over_60min_length_m": 0, "unreachable_length_m": 5000, "crash_count": 2})
        rows = self.rows(output)
        a = [r for r in rows if r["parent_edge_id"] == "EDGE-A"]
        b = [r for r in rows if r["parent_edge_id"] == "EDGE-B"]
        c = [r for r in rows if r["parent_edge_id"] == "EDGE-C"]
        assert all(r["length_method"] == "geodesic" for r in rows)
        assert all(r["available_host_lower"] == r["available_host_upper"] == 1 for r in a)
        assert all(set(h["brand_ids"]) == {"MVNO-ONE", "MVNO-TWO"} for r in a for h in r["host_evidence"] if h["host_network_id"] == "HOST-1")
        assert sum(r["crash_count"] for r in b) == sum(r["fatal_crash_count"] for r in b) == 1
        assert sum(r["fatalities"] for r in b) == 2
        assert all(r["route_status"] == "unreachable" and r["duration_s"] is None and r["over_30min"] is None
                   and r["over_60min"] is None and r["reception_state"] == "unknown" for r in c)
        digest = self.verify(output)
        self.record("independent_2_3_5km_routes_hosts_crashes_and_reverse_alias", {"total_m": 10000, "no_host_m": 3000, "unknown_m": 5000, "potential_upper_m": 8000, "A_hosts": 1, "B_crashes": 1, "B_deaths": 2})
        replay, _ = self.run("baseline-replay", job0)
        assert self.verify(replay) == digest
        self.record("exact_replay_and_actual_metric_geoparquet", {"content_sha256": digest, "crs": 7844, "geometry_type": "LineString"})
        high, hd = self.run("sixty-five", job65)
        self.summary(hd, {"no_coverage_over_30min_length_m": 3000, "no_coverage_over_60min_length_m": 3000})
        self.record("declared_65minute_sensitivity", {"gap_over30_m": 3000, "gap_over60_m": 3000})

        def split(tables):
            features = tables["coverage_prediction"]["rows"]
            replacement = []
            for row in features:
                if "-B-" not in row["coverage_feature_id"]:
                    replacement.append(row)
                    continue
                for i, part in enumerate(self.geometry_oracle["parents"]["B"]["parts"]):
                    child = copy.deepcopy(row)
                    child.update(coverage_feature_id=row["coverage_feature_id"] + "-part" + str(i), geometry=part["polygon_wkb"])
                    replacement.append(child)
            tables["coverage_prediction"]["rows"] = replacement
        divided = self.cohort("split", split)
        split_output, dd = self.run("split-at-crash-vertex", self.job("split", divided))
        b = [r for r in self.rows(split_output) if r["parent_edge_id"] == "EDGE-B"]
        assert len(b) == 2, [(r["length_m"], r["segment_start_fraction"]) for r in b]
        for actual, expected in zip(sorted(r["length_m"] for r in b), [1000, 2000]): close(actual, expected, .02)
        assert sum(r["crash_count"] for r in b) == 1 and sum(r["fatalities"] for r in b) == 2
        self.summary(dd, {"length_m": 10000, "uncovered_length_m": 3000, "crash_count": 2})
        self.record("split_conserves_1plus2km_and_single_boundary_crash", {"part_lengths_m": [1000, 2000], "crashes": 1, "deaths": 2})

        p = self.parameters(baseline, "mocn")
        features = baseline["tables"]["coverage_prediction"]["rows"]
        selected = [r for r in features if ("mocn" in r["coverage_feature_id"]) or ("-A-" not in r["coverage_feature_id"])]
        p["coverage_inputs"] = self.coverage_inputs(selected)
        p["ran_group_evidence"] = [{"group_id": "RAN-SHARED-1", "scope": "RAN", "host_network_ids": ["HOST-1", "HOST-2"],
                                    "source_release_id": baseline["source_id"], "evidence_url": "urn:dhe:synthetic:shared-ran"}]
        mocn, _ = self.run("two-hosts-one-ran", self.job("mocn", baseline, p))
        a = [r for r in self.rows(mocn) if r["parent_edge_id"] == "EDGE-A"]
        assert all(r["available_host_lower"] == r["available_host_upper"] == 2 and r["documented_ran_group_count"] == 1
                   and r["independence_status"] == "documented_shared_ran" for r in a)
        self.record("two_hosts_one_documented_ran_not_independent_paths", {"hosts": 2, "RAN_groups": 1, "end_to_end_independence_established": False})

        for label, update in [("missing-host", lambda p: p.update(coverage_inputs=[v for v in p["coverage_inputs"] if "HOST-3" not in v["coverage_feature_id"]])),
                              ("missing-technology", lambda p: p.update(required_technologies=["4G", "5G"]))]:
            p = self.parameters(baseline, label); update(p)
            result, diagnostics = self.run(label, self.job(label, baseline, p))
            self.summary(diagnostics, {"covered_length_m": 2000, "uncovered_length_m": 0, "unknown_length_m": 8000})
            assert all(r["reception_state"] == "unknown" for r in self.rows(result) if r["parent_edge_id"] == "EDGE-B")
            self.record(label + "_cannot_become_complete_negative", {"known_gap_m": 0, "unknown_m": 8000})

        def missing_extent(tables):
            for domain in tables["coverage_domain"]["rows"]:
                if domain["operator_id"] == "HOST-3": domain["geometry"] = self.geometry_oracle["parents"]["A"]["coverage_polygon_wkb"]
        limited = self.cohort("limited-extent", missing_extent)
        _, diagnostics = self.run("outside-host-domain", self.job("limited-extent", limited))
        self.summary(diagnostics, {"uncovered_length_m": 0, "unknown_length_m": 8000})
        self.record("outside_extent_is_unknown_even_with_negative_feature", {"known_gap_m": 0, "unknown_m": 8000})

        touch_oracle = self.adversarial_oracle["endpoint_touch"]
        def endpoint_touch(tables):
            road = copy.deepcopy(next(r for r in tables["road_edge"]["rows"] if r["edge_id"] == "EDGE-A"))
            road.update(geometry=touch_oracle["line_wkb"], length_m=touch_oracle["expected_length_m"])
            tables["road_edge"]["rows"] = [road]
            feature = copy.deepcopy(next(r for r in tables["coverage_prediction"]["rows"]
                                         if "mocn" not in r["coverage_feature_id"] and r["brand_id"] == "MVNO-ONE"))
            feature["geometry"] = touch_oracle["positive_polygon_wkb"]
            tables["coverage_prediction"]["rows"] = [feature]
        touching = self.cohort("endpoint-touch", endpoint_touch)
        touched, td = self.run("endpoint-touch-shorter-than-tolerance", self.job("endpoint-touch", touching))
        tolerance = touch_oracle["comparison_tolerance_m"]
        close(td["summary"]["length_m"], touch_oracle["expected_length_m"], tolerance)
        close(td["summary"]["unknown_length_m"], touch_oracle["expected_length_m"], tolerance)
        assert td["summary"]["covered_length_m"] == td["summary"]["uncovered_length_m"] == 0
        assert all(r["reception_state"] == "unknown" for r in self.rows(touched))
        self.record("endpoint_touch_below_absolute_tolerance_is_unknown", {"road_length_m": .01, "absolute_tolerance_m": .02,
                    "covered_m": 0, "known_gap_m": 0, "unknown_m": td["summary"]["unknown_length_m"]})

        allocation_oracle = self.adversarial_oracle["overlap_with_equal_gap"]
        def duplicate_area_support(tables):
            tables["road_edge"]["rows"] = [r for r in tables["road_edge"]["rows"] if r["edge_id"] == "EDGE-B"]
            template = tables["area"]["rows"][0]
            tables["area"]["rows"] = [dict(template, **{key: row[key] for key in ("area_code", "geometry")})
                                        for row in allocation_oracle["areas"]]
        overlapping = self.cohort("overlapping-areas", duplicate_area_support)
        overlapped, _ = self.run("area-overlap-with-equal-gap", self.job("overlapping-areas", overlapping))
        bundle = read(overlapped / "bundle.json")
        assert bundle["tables"]["corridor_area_allocation"]["rows"] == []
        contexts = read(overlapped / "corridor-context.json")
        assert len(contexts["ambiguous_allocations"]) == 1, contexts
        self.record("area_union_detects_overlap_hidden_by_equal_gap", {"summed_overlap_m": 3000, "union_m": 2000,
                    "uncovered_m": 1000, "duplicate_m": 1000, "allocation_rows": 0, "ambiguous_groups": 1})

        for label, change, fragment in [("wrong-map-date", {"coverage_reference_date": "2026-07-02"}, "coverage"),
                                        ("invalid-window", {"window_end": WINDOW_START}, "window"),
                                        ("unknown-facility-version", {"facility_versions": [{"facility_id": FACILITY, "facility_version": "absent-version"}]}, "facility")]:
            p = self.parameters(baseline, label); p.update(change)
            self.run(label, self.job(label, baseline, p), fragment)
        mismatch = copy.deepcopy(job0); mismatch["parameters"]["context_radius_m"] = 101.0
        self.run("protocol-settings-mismatch", mismatch, "protocol")
        nonsynthetic = self.job("non-synthetic-constant", baseline)
        nonsynthetic["assets"][0]["receipt"]["access_status"] = "public_download"
        self.run("constant-route-rejects-nonsynthetic-source", nonsynthetic, "synthetic")

        def closed(tables):
            tables["facility"]["rows"][0]["operational_status"] = "closed"
        shut = self.cohort("closed", closed)
        for label, cohort, capability, fragment in [("closed-facility", shut, None, "facility"),
                                                    ("non-emergency-capability", baseline, {"capability": "general_medicine"}, "capability")]:
            self.run(label, self.job(label, cohort, capability=capability), fragment)

        def ambiguous(tables):
            template = next(r for r in tables["road_edge"]["rows"] if r["edge_id"] == "EDGE-B")
            roads = []
            for edge, geometry in zip(["EDGE-B", "EDGE-D"], self.geometry_oracle["ambiguous_parallel_B"]):
                row = copy.deepcopy(template)
                row.update(edge_id=edge, osm_way_id="SYN-" + edge, from_node=edge + "0", to_node=edge + "1", geometry=geometry["wkb"])
                roads.append(row)
            tables["road_edge"]["rows"] = roads
            tables["crash_event"]["rows"] = [r for r in tables["crash_event"]["rows"] if r["source_crash_id"] == "0007"]
        ambiguous_cohort = self.cohort("ambiguous", ambiguous)
        result, diagnostics = self.run("ambiguous-road-match", self.job("ambiguous", ambiguous_cohort))
        assert sum(r["crash_count"] for r in self.rows(result)) == 0
        assert diagnostics["summary"]["unmatched_crash_count"] == 1
        self.record("equidistant_parallel_roads_leave_crash_unmatched", {"crashes_allocated": 0, "unmatched": 1, "margin_m": 2})

        def two_crashes(tables):
            b = copy.deepcopy(next(r for r in tables["crash_event"]["rows"] if r["source_crash_id"] == "0007"))
            other = copy.deepcopy(b)
            point = self.geometry_oracle["parents"]["B"]["positions"]["2000"]
            other.update(source_crash_id="0009", source_severity_label="Hospitalisation", severity_class="hospitalisation",
                         fatalities=0, hospitalised_casualties=1, total_casualties=1, geometry=point["wkb"],
                         source_coordinates={"longitude": str(point["xy"][0]), "latitude": str(point["xy"][1])})
            tables["crash_event"]["rows"] = [b, other]
            tables["road_edge"]["rows"] = [r for r in tables["road_edge"]["rows"] if r["edge_id"] == "EDGE-B"]
        exposure = self.cohort("traffic", two_crashes)
        traffic = [{"parent_edge_id": "EDGE-B", "traffic_vehicle_km": 2000000,
                    "traffic_vehicle_km_status": "observed", "period_start": WINDOW_START, "period_end": WINDOW_END}]
        result, diagnostics = self.run("compatible-traffic-rate", self.job("traffic-known", exposure, traffic=traffic))
        self.summary(diagnostics, {"crash_count": 2, "crash_rate_per_million_vehicle_km": 1})
        assert sum(r["fatalities"] for r in self.rows(result)) == 2
        close(sum(r["total_casualties"] for r in self.rows(result)), 3)
        self.record("two_crashes_two_million_vehiclekm_gives_one_rate", {"crashes": 2, "fatalities": 2, "casualties": 3, "crash_rate": 1})
        for label, payload in [("traffic-unknown", None), ("traffic-zero", [dict(traffic[0], traffic_vehicle_km=0)])]:
            result, diagnostics = self.run(label, self.job(label, exposure, traffic=payload))
            assert diagnostics["summary"]["crash_count"] == 2 and diagnostics["summary"]["crash_rate_per_million_vehicle_km"] is None
            assert all(r["crash_rate_per_million_vehicle_km"] is None for r in self.rows(result))
            self.record(label + "_preserves_burden_but_no_rate", {"crashes": 2, "rate": None})

        shuffled = self.cohort("permuted", reverse=True)
        result, _ = self.run("source-order-permutation", self.job("permuted", shuffled))
        expected, actual = metric_projection(self.rows(output)), metric_projection(self.rows(result))
        assert actual == expected, "Input order changed scientific corridor values"
        scientific_hash = hashlib.sha256(json.dumps(actual, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        self.record("input_order_preserves_sorted_scientific_hash", {"scientific_sha256": scientific_hash, "provenance_identity_changes_retained": True})
        self.crossing_without_node()
        save(self.work / "report-producer-handoff.json", {"baseline": str(output / "bundle.json"), "sixty_five": str(high / "bundle.json"),
                                                         "split": str(split_output / "bundle.json"),
                                                         "ambiguous": str(self.work / "ambiguous-road-match/bundle.json"),
                                                         "ambiguous_expected": {"matched_crashes": 0, "unmatched_crashes": 1, "ambiguous_crashes": 1},
                                                         "baseline_content_sha256": digest})

    def crossing_without_node(self):
        directory = ROOT / "fixtures/foundation/routing"
        assets = copy.deepcopy(read(directory / "receipts.json")["assets"])
        for asset in assets:
            asset["path"] = str(directory / asset["path"])
            asset["terms_path"] = str(directory / asset["terms_path"])
            if asset["role"] == "osm":
                asset["path"] = str(FIXTURE / "analysis-crossing.osm")
                asset["receipt"].update(source_release_id="synthetic_crossing_osm_v1", asset_uri=asset["path"], sha256=sha(Path(asset["path"])))
            elif asset["role"] == "points":
                points = read(Path(asset["path"]))
                points["origins"].append({"origin_id": "crossing_no_node", "coordinates": [145.005, -17.004]})
                path = self.work / "sources/crossing-points.json"; save(path, points)
                asset["path"] = str(path)
                asset["receipt"].update(source_release_id="synthetic_crossing_points_v1", asset_uri=str(path), sha256=sha(path))
        dependency = directory / "facilities.bundle.json"
        operations = [{"source_crs": source, "target_crs": target,
                       "operation_id": "PROJ CRS-to-CRS automatic selection; WGS84 ensemble, coordinate epoch unspecified",
                       "accuracy_m": None, "accuracy_m_status": "unknown", "grid_files": [], "axis_order": "xy"}
                      for source, target in [("EPSG:4326", "EPSG:7844"), ("EPSG:7844", "EPSG:4326")]]
        result, _ = self.run("native-crossing-without-node", {"operation": "route", "assets": assets,
            "dependencies": [{"path": str(dependency), "sha256": sha(dependency)}],
            "parameters": {"profile_model": "synthetic_duration_v1", "scenario_id": "crossing-no-node",
                           "max_snap_distance_m": 100, "closed_way_ids": [], "crs_operations": operations}})
        rows = read(result / "bundle.json")["tables"]["route_time"]["rows"]
        cross = next(r for r in rows if r["origin_id"] == "crossing_no_node" and r["facility_id"] == "ROUTING-MAIN")
        assert cross["route_status"] == "unreachable" and cross["duration_s"] is None
        assert cross["origin_snap_distance_m"] < 1 and cross["destination_snap_distance_m"] < 1
        assert any(r["route_status"] == "reachable" and r["duration_s"] == 1200 for r in rows)
        self.record("native_geometric_crossing_without_node_is_unreachable", {"duration": None, "source_snap_m": cross["origin_snap_distance_m"], "main_road_positive_control_s": 1200})

    def finish(self):
        save(self.work / "qualification.json", {"status": "passed", "checks_passed": len(self.results), "checks": self.results,
             "binary": str(self.binary), "binary_sha256": self.binary_sha256, "runtime": str(self.runtime), "runtime_sha256": sha(self.runtime),
             "geometry_oracle_sha256": sha(FIXTURE / "analysis-geodesic.json"), "network_acquisition": False, "publication_performed": False,
             "adversarial_oracle_sha256": sha(FIXTURE / "analysis-adversarial.json"),
             "scope": "Synthetic source-only inputs, actual native corridor geometry/aggregation and one native OSRM crossing case; no observed road, emergency-service, carrier or response-time validation."})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--existing-binary", action="store_true")
    args = parser.parse_args()
    qualification = Qualification(args.binary, args.runtime, args.output, args.existing_binary)
    qualification.synthetic()
    qualification.finish()


if __name__ == "__main__":
    main()
