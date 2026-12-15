"""Independent Track03 contract oracle; no production routing/geometry claims."""

from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator
from referencing import Registry
from tools.check_contracts import FORMATS, load_json

ROOT = Path(__file__).resolve().parents[1]
OWNED = ("crash_event", "corridor_risk", "corridor_area_allocation")
KNOWN = ("observed", "estimated")


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def near(a, b, tolerance=1e-8):
    return abs(a - b) <= tolerance


def reference_summary(bundle, scenario="baseline"):
    """Reference arithmetic uses explicit IDs and Decimal lengths, not geometry."""
    rows = [r for r in bundle["tables"]["corridor_risk"]["rows"] if r["scenario_id"] == scenario]
    lengths = lambda predicate: sum((Decimal(str(r["length_m"])) for r in rows if predicate(r)), Decimal(0))
    events = {(r["source_release_id"], r["source_crash_id"]): r for r in bundle["tables"]["crash_event"]["rows"]}
    refs = {(x["source_release_id"], x["source_crash_id"]) for r in rows for x in r["matched_crash_refs"]}
    known_gap = lambda r: r["reception_state"] == "predicted_no_host_coverage"
    unknown = lambda r: r["reception_state"] == "unknown"
    return {
        "total_length_m": lengths(lambda r: True),
        "covered_length_m": lengths(lambda r: r["reception_state"] == "predicted_any_host_coverage"),
        "known_no_host_length_m": lengths(known_gap),
        "unknown_reception_length_m": lengths(unknown),
        "possible_no_host_upper_length_m": lengths(lambda r: known_gap(r) or unknown(r)),
        "no_host_over_30min_length_m": lengths(lambda r: known_gap(r) and r["route_status"] == "reachable" and r["duration_s"] > 1800),
        "no_host_over_60min_length_m": lengths(lambda r: known_gap(r) and r["route_status"] == "reachable" and r["duration_s"] > 3600),
        "unreachable_length_m": lengths(lambda r: r["route_status"] == "unreachable"),
        "crash_count": len(refs),
        "fatal_crash_count": sum(events[k]["severity_class"] == "fatal" for k in refs),
        "fatalities": sum(events[k]["fatalities"] for k in refs),
        "hospitalised_casualties": sum(events[k]["hospitalised_casualties"] for k in refs),
    }


def semantic_errors(bundle):
    """Small independent reference checks for the three owned table boundaries."""
    tables = {k: v["rows"] for k, v in bundle["tables"].items()}
    errors = []
    sources = {r["source_release_id"]: r for r in tables.get("source_release", [])}
    events = {(r["source_release_id"], r["source_crash_id"]): r for r in tables.get("crash_event", [])}
    risks = {r["corridor_id"]: r for r in tables.get("corridor_risk", [])}
    if len(events) != len(tables.get("crash_event", [])):
        errors.append("duplicate crash identity")

    def require(condition, message):
        if not condition:
            errors.append(message)

    def admitted(sid):
        source = sources.get(sid, {})
        return source.get("receipt_status") == "verified_asset" and source.get("analysis_eligibility") == "eligible" and source.get("reuse_status") == "permitted"

    for row in events.values():
        require(admitted(row["source_release_id"]), "unadmitted crash source")
        if row["time_status"] in KNOWN:
            start, end = utc(row["observed_start"]), utc(row["observed_end"])
            require(start <= end, "reversed crash interval")
            if row["time_basis"] == "calendar_month_envelope_utc_encoding_not_incident_time":
                year, month = map(int, row["reference_period"].split("-"))
                expected_start = datetime(year, month, 1, tzinfo=timezone.utc)
                expected_end = datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=timezone.utc)
                require((start, end) == (expected_start, expected_end), "invented monthly incident day")
            if row["time_basis"] == "calendar_year_envelope_utc_encoding_not_incident_time":
                year = int(row["reference_period"])
                require((start, end) == (datetime(year, 1, 1, tzinfo=timezone.utc), datetime(year + 1, 1, 1, tzinfo=timezone.utc)), "invalid calendar-year envelope")
            for field, cutoff in [("fatalities_completeness", "fatalities_reporting_cutoff"), ("hospitalised_completeness", "hospitalised_reporting_cutoff")]:
                if row[field] == "within_reporting_window":
                    require(row[cutoff] is not None and end <= utc(row[cutoff] + "T00:00:00Z") + timedelta(days=1), "period beyond completeness cutoff")
        elif row["fatalities_completeness"] == "within_reporting_window" or row["hospitalised_completeness"] == "within_reporting_window":
            errors.append("unknown time cannot certify completeness")
        if row["total_casualties"] is not None:
            for field in ["fatalities", "hospitalised_casualties"]:
                require(row[field] is None or row[field] <= row["total_casualties"], "casualty component exceeds source total")

    parent_groups = defaultdict(list)
    assigned = set()
    for row in risks.values():
        hosts = row["host_evidence"]
        host_ids = [h["host_network_id"] for h in hosts]
        require(len(set(host_ids)) == len(host_ids) and set(host_ids) == set(row["required_host_ids"]), "incomplete or duplicated host universe")
        positive = {h["host_network_id"] for h in hosts if h["state"] == "covered"}
        unknown = {h["host_network_id"] for h in hosts if h["state"] == "unknown"}
        require(row["available_host_lower"] == len(positive) and row["available_host_upper"] == len(positive | unknown), "host bounds do not follow distinct hosts")
        expected_state = "predicted_any_host_coverage" if positive else "unknown" if unknown else "predicted_no_host_coverage"
        require(row["reception_state"] == expected_state, "unknown carrier promoted to no coverage")
        for h in hosts:
            require(all(admitted(s) for s in h["source_release_ids"]), "unadmitted coverage source")
        parts = [row[k] for k in ["covered_length_m", "uncovered_length_m", "unknown_length_m"]]
        require(all(v is not None for v in parts), "coverage length partition must be explicit")
        if all(v is not None for v in parts):
            require(near(sum(parts), row["length_m"], row["length_tolerance_m"]), "coverage length does not conserve segment")
            position = {"predicted_any_host_coverage": 0, "predicted_no_host_coverage": 1, "unknown": 2}[expected_state]
            require(all(near(v, row["length_m"] if i == position else 0, row["length_tolerance_m"]) for i, v in enumerate(parts)), "segment is not homogeneous in reception state")
        group_map = defaultdict(set)
        shared_ran = False
        for g in row["ran_group_evidence"]:
            require(admitted(g["source_release_id"]), "unadmitted RAN evidence source")
            members = set(g["host_network_ids"])
            require(members <= set(row["required_host_ids"]), "RAN evidence names another host")
            shared_ran |= len(members & positive) > 1
            for h in members:
                group_map[h].add(g["group_id"])
        if row["documented_ran_group_count"] is not None:
            require(all(len(group_map[h]) == 1 for h in positive), "RAN count lacks complete evidence")
            require(row["documented_ran_group_count"] == len({next(iter(group_map[h])) for h in positive if group_map[h]}), "RAN count confuses services with physical group")
        if row["independence_status"] == "documented_shared_ran":
            require(shared_ran, "shared-RAN claim lacks evidence")
        if row["route_status"] != "unknown":
            require(row["capability_status"] == "confirmed" and row["capability_receipt_id"] is not None, "unknown capability cannot certify route")
            require(row["route_origin_id"] is not None, "route has no explicit origin")
            for key in ["origin_snap_distance_m", "destination_snap_distance_m"]:
                require(row[key] is not None and row[key] <= row["max_snap_distance_m"], "route has unqualified snap")
        if row["route_status"] == "reachable":
            for threshold, key in [(1800, "over_30min"), (3600, "over_60min")]:
                require(row[key] == (row["duration_s"] > threshold), "threshold is not strict")
        if row["route_support_method"] == "fixed_spacing_midpoint":
            spacing = row["sampling_spacing_m"]
            require(spacing is not None and spacing > 0 and row["length_m"] <= spacing + row["length_tolerance_m"], "long-road centroid shortcut")
        controls = tuple(row[k] for k in ["run_id", "scenario_id", "crash_window_id", "coverage_release_set_id", "graph_version", "profile_hash", "facility_receipt_id"])
        refs = [(x["source_release_id"], x["source_crash_id"]) for x in row["matched_crash_refs"]]
        require(len(refs) == len(set(refs)), "duplicate crash within segment")
        selected = []
        for ref in refs:
            key = controls + ref
            require(key not in assigned, "crash assigned to two subsegments")
            assigned.add(key)
            event = events.get(ref)
            require(event is not None and ref[0] in row["crash_source_release_ids"], "unadmitted matched crash")
            if event is not None:
                require(event["location_status"] == "located", "unlocated crash assigned to road")
                require(event["observed_start"] is not None and event["observed_end"] is not None and utc(event["observed_start"]) >= utc(row["window_start"]) and utc(event["observed_end"]) <= utc(row["window_end"]), "partial crash window assigned as exact")
                selected.append(event)
        require(row["crash_count"] == len(refs), "crash count does not match distinct IDs")
        for field in ["fatalities", "hospitalised_casualties", "total_casualties"]:
            values = [r[field] for r in selected]
            expected = sum(values) if all(v is not None for v in values) else None
            require(row[field] == expected, "casualty total does not match source counts")
        flags = [True if e["severity_class"] == "fatal" or (e["fatalities"] or 0) > 0 else False if e["severity_class"] != "unknown" or e["fatalities"] == 0 else None for e in selected]
        expected_fatal = sum(flags) if all(v is not None for v in flags) else None
        require(row["fatal_crash_count"] == expected_fatal, "fatal crashes confused with fatalities")
        if row["traffic_vehicle_km"] is not None and row["traffic_vehicle_km"] > 0:
            require(admitted(row["traffic_source_release_id"]) and row["traffic_period_start"] == row["window_start"] and row["traffic_period_end"] == row["window_end"], "traffic exposure has wrong support")
            for rate, count in [("crash_rate_per_million_vehicle_km", "crash_count"), ("casualty_rate_per_million_vehicle_km", "total_casualties")]:
                expected = None if row[count] is None else row[count] * 1_000_000 / row["traffic_vehicle_km"]
                require(row[rate] == expected if expected is None else row[rate] is not None and near(row[rate], expected), "rate uses wrong numerator or exposure")
        else:
            require(row["crash_rate_per_million_vehicle_km"] is None and row["casualty_rate_per_million_vehicle_km"] is None, "zero or unknown traffic produces a rate")
        parent_groups[controls + (row["parent_edge_id"],)].append(row)
    for group in parent_groups.values():
        tolerance = max(r["length_tolerance_m"] for r in group)
        parent = group[0]["parent_length_m"]
        require(all(near(r["parent_length_m"], parent, tolerance) for r in group), "parent length changes between children")
        require(near(sum(r["length_m"] for r in group), parent, tolerance), "parent segmentation loses or duplicates length")
        ordered = sorted(group, key=lambda r: r["segment_start_fraction"])
        require(near(ordered[0]["segment_start_fraction"], 0) and near(ordered[-1]["segment_end_fraction"], 1), "parent fraction support incomplete")
        require(all(a["segment_end_fraction"] <= b["segment_start_fraction"] + 1e-8 and near(a["segment_end_fraction"], b["segment_start_fraction"]) for a, b in zip(ordered, ordered[1:])), "parent fractions overlap or leave a gap")
    allocation_groups = defaultdict(list)
    for row in tables.get("corridor_area_allocation", []):
        risk = risks.get(row["corridor_id"])
        require(risk is not None, "allocation references absent corridor")
        if risk is not None:
            require(row["segment_id"] == risk["segment_id"] and row["run_id"] == risk["run_id"], "allocation identity mismatch")
            require(near(row["overlap_length_m"], risk["length_m"] * row["overlap_weight"], risk["length_tolerance_m"]), "area length/weight mismatch")
        allocation_groups[(row["corridor_id"], row["area_type"], row["geography_version"])].append(row)
    for group in allocation_groups.values():
        residual = group[0]["uncovered_weight"]
        require(all(near(r["uncovered_weight"], residual) for r in group) and near(sum(r["overlap_weight"] for r in group) + residual, 1), "area allocation does not conserve length")
    return errors


class CorridorContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = load_json(ROOT / "contracts/0.1.0/schema.json")
        cls.extension = load_json(ROOT / "contracts/track-03/0.1.0/schema.json")
        cls.catalogue = load_json(ROOT / "contracts/track-03/0.1.0/catalogue.json")
        cls.fixture = load_json(ROOT / "fixtures/corridor/minimal.json")
        cls.expected = load_json(ROOT / "fixtures/corridor/expectations.json")
        defs = {**deepcopy(cls.shared["$defs"]), **cls.extension["$defs"]}
        defs["run_manifest"]["properties"]["contract_versions"]["propertyNames"]["enum"] += list(OWNED)
        cls.validators = {}
        for name in cls.fixture["tables"]:
            schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$defs": defs, "$ref": f"#/$defs/{name}"}
            Draft202012Validator.check_schema(schema)
            cls.validators[name] = Draft202012Validator(schema, registry=Registry(), format_checker=FORMATS)

    def row(self, name, index=0):
        return deepcopy(self.fixture["tables"][name]["rows"][index])

    def row_errors(self, table, row):
        return [e.message for e in self.validators[table].iter_errors(row)]

    def rejected_row(self, table, row):
        self.assertTrue(self.row_errors(table, row))

    def changed(self, table, index, **fields):
        value = deepcopy(self.fixture)
        value["tables"][table]["rows"][index].update(fields)
        return value

    def test_shared_definitions_are_not_replaced(self):
        self.assertFalse(set(self.shared["$defs"]) & set(self.extension["$defs"]))
        self.assertEqual(set(self.catalogue["tables"]), set(OWNED))

    def test_fixture_rows_have_valid_structural_contracts(self):
        for name, table in self.fixture["tables"].items():
            for row in table["rows"]:
                with self.subTest(table=name): self.assertEqual(self.row_errors(name, row), [])

    def test_known_answer_arithmetic_is_independent(self):
        actual = reference_summary(self.fixture)
        for key, value in self.expected["baseline"].items():
            if key in actual: self.assertEqual(actual[key], value, key)
        self.assertEqual(semantic_errors(self.fixture), [])

    def test_crash_identifier_keeps_leading_zeroes(self):
        row = self.row("crash_event")
        self.assertEqual(row["source_crash_id"], "0007")
        row["source_crash_id"] = 7; self.rejected_row("crash_event", row)

    def test_known_count_cannot_be_null(self):
        row = self.row("crash_event"); row["fatalities"] = None
        self.rejected_row("crash_event", row)

    def test_unknown_hospitalised_count_cannot_be_zero(self):
        row = self.row("crash_event"); row["hospitalised_casualties_status"] = "unknown"
        self.rejected_row("crash_event", row)

    def test_suppressed_count_stays_null(self):
        row = self.row("crash_event"); row.update(total_casualties=None, total_casualties_status="suppressed")
        self.assertEqual(self.row_errors("crash_event", row), [])
        row["total_casualties"] = 0; self.rejected_row("crash_event", row)

    def test_source_sentinel_is_not_a_valid_count(self):
        row = self.row("crash_event"); row["fatalities"] = -9
        self.rejected_row("crash_event", row)

    def test_month_is_interval_not_incident_day(self):
        row = self.row("crash_event")
        self.assertIsNone(row["source_time_fields"]["day"])
        self.assertIsNone(row["source_timezone"])
        wrong = self.changed("crash_event", 0, observed_start="2025-02-08T00:00:00Z")
        self.assertIn("invented monthly incident day", semantic_errors(wrong))

    def test_month_encoding_cannot_claim_observed_instant(self):
        row = self.row("crash_event"); row["time_status"] = "observed"
        self.rejected_row("crash_event", row)

    def test_missing_coordinates_are_valid_nonspatial_evidence(self):
        row = self.row("crash_event"); row.update(location_status="missing_coordinates", geometry=None)
        self.assertEqual(self.row_errors("crash_event", row), [])
        row["geometry"] = self.row("crash_event")["geometry"]
        self.rejected_row("crash_event", row)

    def test_unsupported_crs_cannot_be_relabelled_as_point(self):
        row = self.row("crash_event"); row.update(location_status="unsupported_crs", source_crs="UNKNOWN")
        self.rejected_row("crash_event", row)

    def test_partial_area_key_is_rejected(self):
        row = self.row("crash_event"); row["area_code"] = "Cairns Region"
        self.rejected_row("crash_event", row)

    def test_completeness_cutoff_is_separate_from_revision(self):
        row = self.row("crash_event")
        self.assertEqual(row["revision_status"], "may_be_revised")
        wrong = self.changed("crash_event", 0, hospitalised_reporting_cutoff="2025-01-31")
        self.assertIn("period beyond completeness cutoff", semantic_errors(wrong))

    def test_prohibited_source_cannot_enter_analysis(self):
        wrong = self.changed("source_release", 0, reuse_status="prohibited")
        self.assertIn("unadmitted crash source", semantic_errors(wrong))

    def test_two_brands_share_one_host(self):
        row = self.row("corridor_risk")
        self.assertEqual(len(row["host_evidence"][0]["brand_ids"]), 2)
        self.assertEqual(row["available_host_lower"], 1)
        wrong = self.changed("corridor_risk", 0, available_host_lower=2)
        self.assertIn("host bounds do not follow distinct hosts", semantic_errors(wrong))

    def test_missing_host_is_not_complete_no_coverage(self):
        wrong = self.changed("corridor_risk", 2, reception_state="predicted_no_host_coverage")
        self.assertIn("unknown carrier promoted to no coverage", semantic_errors(wrong))

    def test_no_coverage_requires_explicit_basis(self):
        row = self.row("corridor_risk", 1)
        row["host_evidence"][0]["no_coverage_basis"] = None
        self.rejected_row("corridor_risk", row)

    def test_coverage_partition_conserves_length(self):
        wrong = self.changed("corridor_risk", 1, unknown_length_m=1)
        self.assertIn("coverage length does not conserve segment", semantic_errors(wrong))

    def test_mocn_is_two_services_one_documented_ran(self):
        row = self.row("corridor_risk", 3)
        self.assertEqual((row["available_host_lower"], row["documented_ran_group_count"]), (2, 1))
        wrong = self.changed("corridor_risk", 3, documented_ran_group_count=2)
        self.assertIn("RAN count confuses services with physical group", semantic_errors(wrong))
        row["independence_status"] = "two_independent_physical_networks"
        self.rejected_row("corridor_risk", row)

    def test_unreachable_does_not_get_duration_or_flags(self):
        row = self.row("corridor_risk", 2); self.assertIsNone(row["duration_s"])
        row["duration_s"] = 0; self.rejected_row("corridor_risk", row)
        row = self.row("corridor_risk", 2); row["over_60min"] = True
        self.rejected_row("corridor_risk", row)

    def test_unknown_capability_cannot_certify_unreachable(self):
        wrong = self.changed("corridor_risk", 2, capability_status="unknown")
        self.assertIn("unknown capability cannot certify route", semantic_errors(wrong))

    def test_strict_thirty_and_sixty_minute_boundaries(self):
        for seconds, over30, over60 in zip(self.expected["thresholds"]["seconds"], self.expected["thresholds"]["over_30min"], self.expected["thresholds"]["over_60min"]):
            self.assertEqual(seconds > 1800, over30); self.assertEqual(seconds > 3600, over60)
        wrong = self.changed("corridor_risk", 1, duration_s=1800, over_30min=True)
        self.assertIn("threshold is not strict", semantic_errors(wrong))

    def test_sixty_five_minute_sensitivity(self):
        fixture = self.changed("corridor_risk", 1, duration_s=3900, over_60min=True)
        actual = reference_summary(fixture)
        self.assertEqual(actual["no_host_over_30min_length_m"], 3000)
        self.assertEqual(actual["no_host_over_60min_length_m"], 3000)

    def test_fixed_spacing_rejects_long_road_centroid(self):
        wrong = self.changed("corridor_risk", 1, route_support_method="fixed_spacing_midpoint", sampling_spacing_m=1000, sampling_spacing_m_status="estimated")
        self.assertIn("long-road centroid shortcut", semantic_errors(wrong))

    def test_fatal_crash_is_not_two_fatalities(self):
        row = self.row("corridor_risk", 1)
        self.assertEqual((row["fatal_crash_count"], row["fatalities"]), (1, 2))
        wrong = self.changed("corridor_risk", 1, fatal_crash_count=2)
        self.assertIn("fatal crashes confused with fatalities", semantic_errors(wrong))

    def test_split_preserves_length_and_deduplicates_crash(self):
        fixture = deepcopy(self.fixture); rows = fixture["tables"]["corridor_risk"]["rows"]
        b = rows.pop(1); parts = load_json(ROOT / "fixtures/corridor/analysis-geodesic.json")["parents"]["B"]["parts"]
        for index, length in enumerate([1000, 2000]):
            child = deepcopy(b); child.update(corridor_id=f'B-split-{index}', segment_id=f'B{index}', length_m=length, uncovered_length_m=length, segment_start_fraction=0 if index == 0 else 1/3, segment_end_fraction=1/3 if index == 0 else 1, geometry=parts[index]["wkb"])
            if index == 1:
                child.update(matched_crash_refs=[], crash_count=0, fatal_crash_count=0, fatalities=0, hospitalised_casualties=0, total_casualties=0)
            rows.append(child)
        fixture["tables"]["corridor_area_allocation"]["rows"] = []
        self.assertEqual(semantic_errors(fixture), [])
        summary = reference_summary(fixture)
        self.assertEqual((summary["total_length_m"], summary["fatal_crash_count"], summary["fatalities"]), (10000, 1, 2))
        rows[-1]["matched_crash_refs"] = deepcopy(rows[-2]["matched_crash_refs"])
        self.assertIn("crash assigned to two subsegments", semantic_errors(fixture))

    def test_partial_month_is_not_assigned_to_narrow_day_window(self):
        wrong = self.changed("corridor_risk", 1, window_start="2025-02-08T00:00:00Z")
        self.assertIn("partial crash window assigned as exact", semantic_errors(wrong))

    def test_traffic_rate_has_correct_count_and_denominator(self):
        self.assertEqual(Decimal(2) * 1_000_000 / Decimal(2_000_000), Decimal(1))
        wrong = self.changed("corridor_risk", 1, traffic_vehicle_km=0, traffic_vehicle_km_status="observed", crash_rate_per_million_vehicle_km=0, crash_rate_per_million_vehicle_km_status="estimated")
        self.assertIn("zero or unknown traffic produces a rate", semantic_errors(wrong))

    def test_boundary_allocation_is_separate_and_conserves_length(self):
        self.assertIsNone(self.catalogue["tables"]["corridor_area_allocation"]["geometry_type"])
        wrong = self.changed("corridor_area_allocation", 0, overlap_weight=.9, overlap_length_m=1800, uncovered_weight=0)
        self.assertIn("area allocation does not conserve length", semantic_errors(wrong))

    def test_input_order_does_not_change_reference_values(self):
        fixture = deepcopy(self.fixture)
        for table in fixture["tables"].values(): table["rows"].reverse()
        self.assertEqual(reference_summary(fixture), reference_summary(self.fixture))
        self.assertEqual(semantic_errors(fixture), [])


if __name__ == "__main__":
    unittest.main()
