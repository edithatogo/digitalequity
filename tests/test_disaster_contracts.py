"""Independent staged Track04 field and logic oracle; no production graph engine."""
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
import unittest

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT if (ROOT / "contracts/0.1.0/schema.json").exists() else ROOT.parent / "digital-health-equity"
OWNED = ("hazard_extent", "outage_event", "infrastructure_dependency", "isolation_scenario")


def read(path):
    return json.loads(Path(path).read_text())


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def bounds(populations, mobile, ground):
    """Per-origin ternary facts; no failure probabilities or carrier independence."""
    output = {"total": sum(populations.values()), "mobile_lower": 0, "mobile_upper": 0,
              "ground_lower": 0, "ground_upper": 0, "joint_lower": 0, "joint_upper": 0, "unknown": 0}
    for origin, population in populations.items():
        m, r = mobile[origin], ground[origin]
        output["mobile_lower"] += population if m is True else 0
        output["mobile_upper"] += population if m is not False else 0
        output["ground_lower"] += population if r is True else 0
        output["ground_upper"] += population if r is not False else 0
        output["joint_lower"] += population if m is True and r is True else 0
        output["joint_upper"] += population if m is not False and r is not False else 0
        output["unknown"] += population if m is None or r is None else 0
    return output


def group_truth(members, rule, complete):
    if rule == "all_of":
        if False in members:
            return False
        return True if complete and members and all(value is True for value in members) else None
    if rule == "any_of":
        if True in members:
            return True
        return False if complete and members and all(value is False for value in members) else None
    raise ValueError("unknown group rule")


def dependency_truth(groups):
    required = [group_truth(g["members"], g["rule"], g["complete"]) for g in groups if g["required"]]
    return group_truth(required, "all_of", True)


def explicit_duration(raw, encoding):
    if encoding in ("ambiguous", "unknown"):
        return None
    if encoding == "hh:mm":
        match = re.fullmatch(r"([0-9]+):([0-5][0-9])", raw)
        if not match:
            raise ValueError("invalid declared hours/minutes")
        hours, minutes = map(int, match.groups())
        return Decimal(hours * 3600 + minutes * 60)
    value = Decimal(raw)
    if not value.is_finite() or value < 0:
        raise ValueError("invalid duration")
    if encoding == "decimal_hours":
        return value * 3600
    if encoding == "seconds":
        return value
    raise ValueError("unknown duration encoding")


def backup_window(grid_s, backup_lower_s, backup_upper_s):
    if min(grid_s, backup_lower_s, backup_upper_s) < 0 or backup_lower_s > backup_upper_s:
        raise ValueError("invalid duration interval")
    return max(0, grid_s - backup_upper_s), max(0, grid_s - backup_lower_s)


def union_bounds(total, groups):
    if not groups or any(value < 0 or value > total for value in groups):
        raise ValueError("invalid marginal vulnerability count")
    return max(groups), min(total, sum(groups))


def ternary_partition_exists(total, mobile, ground, joint, unknown):
    """Construct a nonnegative 3x3 witness; do not choose a true overlap."""
    ml, mu = mobile
    rl, ru = ground
    jl, ju = joint
    if not (0 <= ml <= mu <= total and 0 <= rl <= ru <= total
            and 0 <= jl <= ju <= total and 0 <= unknown <= total):
        return False
    both_unknown = (mu - ml) + (ru - rl) - unknown
    mixed = ju - jl - both_unknown
    # Choose true/unknown cell c so unknown/true=mixed-c and every
    # remaining cell is nonnegative. Different feasible c values and
    # different exact joint totals remain valid possibilities.
    lower_c = max(0, mixed - (rl - jl), mixed - (mu - ml - both_unknown))
    upper_c = min(mixed, ml - jl, ru - rl - both_unknown)
    tolerance = max(1e-8, abs(total) * 1e-12)
    if lower_c > upper_c + tolerance:
        return False
    c = (lower_c + upper_c) / 2
    g = mixed - c
    cells = [jl, ml - jl - c, c,
             rl - jl - g, total - mu - ru + ju, ru - rl - c - both_unknown,
             g, mu - ml - g - both_unknown, both_unknown]
    return min(cells) >= -tolerance and abs(sum(cells) - total) <= tolerance


def semantic_errors(bundle):
    errors = []
    tables = {key: value["rows"] for key, value in bundle["tables"].items()}
    areas = {(r["area_type"], r["area_code"], r["geography_version"]): r for r in tables.get("area", [])}
    origins = {r["origin_id"]: r for r in tables.get("care_origin", [])}
    groups = defaultdict(list)

    def require(condition, message):
        if not condition:
            errors.append(message)

    for row in tables.get("hazard_extent", []):
        if row["temporal_status"] == "valid_interval":
            start, end = utc(row["observed_start"]), utc(row["observed_end"])
            require(start < end, "empty or reversed hazard interval")
            if row["time_basis"] == "source_epoch_ms_utc_declared":
                raw = row["source_time_fields"]
                require(start.timestamp() * 1000 == raw["start_raw"] and end.timestamp() * 1000 == raw["end_raw"], "canonical hazard dates differ from retained native epochs")
        if row["fire_type_raw"] == "Unknown":
            require(row["fire_type"] == "unknown", "unknown fire type was inferred from another label")
    for row in tables.get("outage_event", []):
        if row["interval_status"] == "valid":
            duration = (utc(row["end_at"]) - utc(row["start_at"])).total_seconds()
            require(duration > 0, "empty or negative outage interval")
            require(row["outage_duration_s"] == duration, "outage duration is not seconds from UTC endpoints")
        if row["reported_duration_s"] is not None:
            expected = explicit_duration(row["reported_duration_raw"], row["reported_duration_format"])
            require(expected is not None and Decimal(str(row["reported_duration_s"])) == expected, "reported duration has no explicit compatible encoding")
        require(all((a["area_type"], a["area_code"], a["geography_version"]) in areas for a in row["affected_area_keys"]), "outage area key is unadmitted")
    for row in tables.get("infrastructure_dependency", []):
        key = tuple(row[k] for k in ["dependency_version", "downstream_asset_type", "downstream_asset_id", "downstream_asset_version", "dependency_group_id"])
        groups[key].append(row)
        if row["backup_duration_lower_s"] is not None and row["backup_duration_upper_s"] is not None:
            require(row["backup_duration_lower_s"] <= row["backup_duration_upper_s"], "backup interval is reversed")
        if row["valid_from"] and row["valid_to"]:
            require(utc(row["valid_from"]) < utc(row["valid_to"]), "dependency validity is reversed")
        if row["downstream_asset_type"] == "care_origin":
            require(row["downstream_asset_id"] in origins, "dependency refers to absent origin")
    for group in groups.values():
        for field in ["group_rule", "group_required", "topology_complete"]:
            require(len({r[field] for r in group}) == 1, "inconsistent dependency-group rule or completeness")
    for row in tables.get("isolation_scenario", []):
        key = tuple(row[k] for k in ["area_type", "area_code", "geography_version"])
        require(key in areas, "isolation area is absent")
        if key in areas:
            require(row["geometry"] == areas[key]["geometry"], "isolation geometry creates finer support than its exact area")
        require(utc(row["scenario_start"]) < utc(row["scenario_end"]), "isolation time window is empty or reversed")
        require(all(identity in origins for identity in row["origin_ids"]), "isolation origin reference absent")
        selected = [origins[identity] for identity in row["origin_ids"] if identity in origins]
        known_population = sum(o["population"] for o in selected if o["population"] is not None)
        missing = sum(o["population"] is None for o in selected)
        require(row["unknown_population_origins"] == missing, "missing population origin count differs from support")
        require(row["partial_known_population"] == known_population, "partial known population does not conserve origin mass")
        # These independent quantities remain checkable with unknown population.
        lower, upper = row["mobile_outage_duration_lower_s"], row["mobile_outage_duration_upper_s"]
        require((lower is None) == (upper is None), "partial outage-duration bounds")
        if lower is not None and upper is not None:
            require(0 <= lower <= upper, "scenario outage duration bounds reversed")
            window_s = (utc(row["scenario_end"]) - utc(row["scenario_start"])).total_seconds()
            require(upper <= window_s + max(1e-8, window_s * 1e-12), "outage duration exceeds scenario window")
        if row["route_change_basis"] == "closures_only_same_static_graph" and row["mean_route_change_s"] is not None:
            require(row["mean_route_change_s"] >= 0, "edge removal improved static shortest travel time")
        if missing:
            require(row["scenario_population"] is None, "missing population promoted to known total")
            continue
        total = row["scenario_population"]
        require(total == known_population, "scenario population does not conserve origin mass")
        if total is None:
            continue
        require(row["baseline_population"] == total, "baseline and scenario denominator differ without a declared cohort change")
        require(row["unknown_population"] is not None and 0 <= row["unknown_population"] <= total, "unknown population exceeds eligible population")
        for prefix in ["exposed_population", "mobile_loss", "ground_route_loss", "joint_isolation", "vulnerability_union"]:
            lower, upper = row[prefix + "_lower"], row[prefix + "_upper"]
            require((lower is None) == (upper is None), "partial population bounds")
            if lower is not None and upper is not None:
                require(0 <= lower <= upper <= total, "unordered or excessive population bounds")
        if row["evidence_mode"] != "hazard_exposure_screening":
            ml, mu = row["mobile_loss_lower"], row["mobile_loss_upper"]
            rl, ru = row["ground_route_loss_lower"], row["ground_route_loss_upper"]
            jl, ju = row["joint_isolation_lower"], row["joint_isolation_upper"]
            if all(v is not None for v in [ml, mu, rl, ru, jl, ju]):
                require(max(0, ml + rl - total) <= jl <= min(ml, rl), "joint lower bound is not an intersection")
                require(jl <= ju <= min(mu, ru), "joint upper bound is not an intersection")
                require(max(mu - ml, ru - rl, ju - jl) <= row["unknown_population"], "uncertainty width exceeds declared unknown population")
                require(ternary_partition_exists(total, (ml, mu), (rl, ru), (jl, ju), row["unknown_population"]),
                        "infeasible per-origin ternary loss partition")
        person_hours = row["conditional_person_hours_upper"]
        if person_hours is not None:
            window_s = (utc(row["scenario_end"]) - utc(row["scenario_start"])).total_seconds()
            affected = row["mobile_loss_upper"] if row["mobile_loss_upper"] is not None else total
            duration = row["mobile_outage_duration_upper_s"]
            ceiling = affected * ((window_s if duration is None else duration) / 3600)
            require(person_hours <= ceiling + max(1e-8, abs(ceiling) * 1e-12),
                    "person-hours exceed mobile population and time support")
    return errors


class DisasterContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = read(REPO / "contracts/0.1.0/schema.json")
        cls.extension = read(ROOT / "contracts/track-04/0.1.0/schema.json")
        cls.fixture = read(ROOT / "fixtures/disaster/minimal.json")
        cls.expected = read(ROOT / "fixtures/disaster/expectations.json")
        care_defs = read(REPO / "contracts/track-02/0.1.0/schema.json")["$defs"]
        defs = {**deepcopy(cls.shared["$defs"]), **care_defs, **cls.extension["$defs"]}
        defs["run_manifest"]["properties"]["contract_versions"]["propertyNames"]["enum"] += ["care_origin", *OWNED]
        cls.validators = {}
        for table in cls.fixture["tables"]:
            schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$defs": defs, "$ref": "#/$defs/" + table}
            Draft202012Validator.check_schema(schema)
            cls.validators[table] = Draft202012Validator(schema, format_checker=FormatChecker(), registry=Registry())

    def row(self, name, index=0):
        return deepcopy(self.fixture["tables"][name]["rows"][index])

    def row_errors(self, name, row):
        return [error.message for error in self.validators[name].iter_errors(row)]

    def rejected(self, name, row):
        self.assertTrue(self.row_errors(name, row))

    def changed(self, name, index=0, **fields):
        value = deepcopy(self.fixture)
        value["tables"][name]["rows"][index].update(fields)
        return value

    def missing_population_fixture(self):
        value = deepcopy(self.fixture)
        value["tables"]["population"]["rows"][0].update(
            source_count=None, source_count_status="unknown", value_status="unknown")
        for origin in value["tables"]["care_origin"]["rows"]:
            origin.update(population=None, population_status="unknown")
        value["tables"]["isolation_scenario"]["rows"] = value["tables"]["isolation_scenario"]["rows"][:1]
        row = value["tables"]["isolation_scenario"]["rows"][0]
        row.update(unknown_population_origins=3, partial_known_population=0)
        fields = ["baseline_population", "scenario_population", "unknown_population", "comparable_route_population"]
        fields += [prefix + "_" + bound for prefix in ["exposed_population", "mobile_loss", "ground_route_loss", "joint_isolation", "conditional_person_hours", "vulnerability_union"] for bound in ["lower", "upper"]]
        for field in fields:
            row[field] = None
            if row[field + "_status"] != "not_applicable":
                row[field + "_status"] = "unknown"
        return value

    def test_validity_instants_accept_subseconds_and_offsets(self):
        for start in ["2026-07-01T00:00:00Z", "2026-07-01T10:00:00+10:00"]:
            value = self.changed("infrastructure_dependency", valid_from=start, valid_to="2026-07-01T00:00:00.500Z")
            self.assertEqual(semantic_errors(value), [])

    def test_validity_instants_reject_equivalent_and_reversed_endpoints(self):
        for start, end in [
            ("2026-07-01T00:00:00Z", "2026-07-01T10:00:00+10:00"),
            ("2026-07-01T00:00:00.500Z", "2026-07-01T00:00:00Z"),
            ("2026-07-01T00:00:01Z", "2026-07-01T10:00:00+10:00"),
        ]:
            value = self.changed("infrastructure_dependency", valid_from=start, valid_to=end)
            self.assertIn("dependency validity is reversed", semantic_errors(value))

    def test_missing_population_preserves_valid_independent_duration(self):
        for lower, upper in [(3600, 7200), (0, 0), (None, None)]:
            value = self.missing_population_fixture()
            row = value["tables"]["isolation_scenario"]["rows"][0]
            for field, bound in [("mobile_outage_duration_lower_s", lower), ("mobile_outage_duration_upper_s", upper)]:
                row[field], row[field + "_status"] = bound, "unknown" if bound is None else "estimated"
            self.assertEqual(self.row_errors("isolation_scenario", row), [])
            self.assertEqual(semantic_errors(value), [])

    def test_missing_population_cannot_bypass_duration_bounds(self):
        for lower, upper, message in [
            (7200, 3600, "scenario outage duration bounds reversed"),
            (3600, None, "partial outage-duration bounds"),
            (None, 7200, "partial outage-duration bounds"),
        ]:
            with self.subTest(lower=lower, upper=upper):
                value = self.missing_population_fixture()
                row = value["tables"]["isolation_scenario"]["rows"][0]
                for field, bound in [("mobile_outage_duration_lower_s", lower), ("mobile_outage_duration_upper_s", upper)]:
                    row[field], row[field + "_status"] = bound, "unknown" if bound is None else "estimated"
                self.assertIn(message, semantic_errors(value))

    def test_missing_population_does_not_skip_static_route_monotonicity(self):
        value = self.missing_population_fixture()
        value["tables"]["isolation_scenario"]["rows"][0]["mean_route_change_s"] = -1
        self.assertIn("edge removal improved static shortest travel time", semantic_errors(value))

    def test_owned_definitions_do_not_replace_shared_contracts(self):
        self.assertFalse(set(self.shared["$defs"]) & set(self.extension["$defs"]))

    def test_minimal_rows_are_structurally_valid(self):
        for name, table in self.fixture["tables"].items():
            for row in table["rows"]:
                with self.subTest(table=name): self.assertEqual(self.row_errors(name, row), [])
        self.assertEqual(semantic_errors(self.fixture), [])

    def test_origin_mass_and_baseline_routes(self):
        origins = self.fixture["tables"]["care_origin"]["rows"]
        self.assertEqual([r["population"] for r in origins], [40, 35, 25])
        self.assertEqual(sum(r["sampling_weight"] for r in origins), 1)
        routes = [r for r in self.fixture["tables"]["route_time"]["rows"] if r["scenario_id"] == "baseline"]
        self.assertEqual([r["duration_s"] for r in routes], [1200, 2400, 900])

    def test_known_75_35_35_is_intersection_not_sum(self):
        actual = bounds(self.expected["population"], {"X": True, "Y": True, "Z": False}, {"X": False, "Y": True, "Z": False})
        self.assertEqual(actual, self.expected["conditional"])
        self.assertNotEqual(actual["joint_lower"], 110)

    def test_incomplete_serving_relation_remains_40_to_75_and_0_to_35(self):
        actual = bounds(self.expected["population"], {"X": True, "Y": None, "Z": False}, {"X": False, "Y": True, "Z": False})
        self.assertEqual(actual, self.expected["incomplete"])

    def test_exposure_is_not_a_numeric_loss(self):
        row = self.row("isolation_scenario", 2)
        self.assertEqual(row["exposed_population_lower"], 75)
        self.assertIsNone(row["mobile_loss_lower"])
        row.update(mobile_loss_lower=75, mobile_loss_lower_status="estimated")
        self.rejected("isolation_scenario", row)

    def test_measure_status_preserves_known_unknown_and_suppressed(self):
        row = self.row("isolation_scenario"); row["mobile_loss_lower"] = None
        self.rejected("isolation_scenario", row)
        row = self.row("outage_event"); row.update(affected_services=0, affected_services_status="unknown")
        self.rejected("outage_event", row)
        row.update(affected_services=None, affected_services_status="suppressed")
        self.assertEqual(self.row_errors("outage_event", row), [])

    def test_population_bounds_are_ordered_and_bounded(self):
        self.assertIn("unordered or excessive population bounds", semantic_errors(self.changed("isolation_scenario", mobile_loss_lower=80, mobile_loss_upper=75)))
        self.assertIn("unordered or excessive population bounds", semantic_errors(self.changed("isolation_scenario", exposed_population_upper=101)))

    def test_joint_bound_cannot_add_two_risks(self):
        errors = semantic_errors(self.changed("isolation_scenario", joint_isolation_lower=110, joint_isolation_upper=110))
        self.assertIn("joint lower bound is not an intersection", errors)

    def test_unknown_population_explains_interval_width(self):
        self.assertIn("uncertainty width exceeds declared unknown population", semantic_errors(self.changed("isolation_scenario", 1, unknown_population=0)))

    def test_ternary_partition_rejects_impossible_unknown_union_and_joint(self):
        for values in [
            dict(joint_isolation_lower=10, joint_isolation_upper=35, unknown_population=25),
            dict(mobile_loss_lower=0, mobile_loss_upper=25,
                 ground_route_loss_lower=0, ground_route_loss_upper=25,
                 joint_isolation_lower=0, joint_isolation_upper=0, unknown_population=25),
        ]:
            with self.subTest(values=values):
                self.assertIn("infeasible per-origin ternary loss partition",
                              semantic_errors(self.changed("isolation_scenario", **values)))
        # Marginal totals do not identify the actual overlap. Any feasible
        # exact overlap is permitted when all per-origin outcomes are known.
        for joint in (10, 20, 35):
            value = self.changed("isolation_scenario", joint_isolation_lower=joint,
                                 joint_isolation_upper=joint, unknown_population=0)
            self.assertEqual(semantic_errors(value), [])

    def test_person_hours_cannot_exceed_mobile_mass_and_time_support(self):
        for duration, hours, rejected in [
            (14400, 300, False), (14400, 10000, True),
            (0, 0, False), (0, 1, True),
            (None, 1200, False), (None, 1201, True),
        ]:
            value = self.changed("isolation_scenario",
                                 conditional_person_hours_lower=0,
                                 conditional_person_hours_upper=hours,
                                 conditional_person_hours_lower_status="estimated",
                                 conditional_person_hours_upper_status="estimated")
            row = value["tables"]["isolation_scenario"]["rows"][0]
            for side in ("lower", "upper"):
                row["mobile_outage_duration_" + side + "_s"] = duration
                row["mobile_outage_duration_" + side + "_s_status"] = "unknown" if duration is None else "estimated"
            errors = semantic_errors(value)
            if rejected:
                self.assertIn("person-hours exceed mobile population and time support", errors)
            else:
                self.assertEqual(errors, [])

    def test_outage_window_bound_applies_even_with_missing_population(self):
        for missing in (False, True):
            for duration, rejected in [(57600, False), (57600.5, True)]:
                value = self.missing_population_fixture() if missing else deepcopy(self.fixture)
                row = value["tables"]["isolation_scenario"]["rows"][0]
                for side in ("lower", "upper"):
                    row["mobile_outage_duration_" + side + "_s"] = duration
                    row["mobile_outage_duration_" + side + "_s_status"] = "estimated"
                errors = semantic_errors(value)
                if rejected:
                    self.assertIn("outage duration exceeds scenario window", errors)
                else:
                    self.assertEqual(errors, [])

    def test_missing_population_origin_is_not_zero(self):
        value = self.changed("care_origin", 1, population=None, population_status="unknown")
        self.assertIn("missing population promoted to known total", semantic_errors(value))

    def test_missing_population_does_not_certify_other_area_totals(self):
        row = self.row("isolation_scenario")
        row["unknown_population_origins"] = 1
        fields = ["baseline_population", "scenario_population", "unknown_population"]
        fields += [prefix + "_" + bound for prefix in ["mobile_loss", "ground_route_loss", "joint_isolation"] for bound in ["lower", "upper"]]
        for field in fields:
            row[field], row[field + "_status"] = None, "unknown"
        self.assertEqual(row["exposed_population_lower"], 75)
        self.rejected("isolation_scenario", row)

    def test_unknown_origin_reference_is_rejected(self):
        self.assertIn("isolation origin reference absent", semantic_errors(self.changed("isolation_scenario", origin_ids=["invented"])))

    def test_output_geometry_has_exact_shared_area_support(self):
        self.assertIn("isolation geometry creates finer support than its exact area", semantic_errors(self.changed("isolation_scenario", geometry="invented")))

    def test_feature_proxy_is_not_promoted_to_incident_identity(self):
        row = self.row("hazard_extent"); row["source_event_id"] = "invented-fire"
        self.rejected("hazard_extent", row)

    def test_invalid_geometry_is_not_canonical_vector_evidence(self):
        row = self.row("hazard_extent"); row["geometry_status"] = "invalid"
        self.rejected("hazard_extent", row)

    def test_future_scenario_is_not_an_observed_burn(self):
        row = self.row("hazard_extent"); row.update(scenario_horizon_year=2100, scenario_horizon_year_status="estimated")
        self.rejected("hazard_extent", row)

    def test_reversed_source_time_is_not_swapped_or_hidden(self):
        row = self.row("hazard_extent", 1)
        self.assertIsNone(row["observed_start"])
        self.assertGreater(row["source_time_fields"]["start_raw"], row["source_time_fields"]["end_raw"])
        wrong = self.changed("hazard_extent", observed_end="2026-06-30T00:00:00Z")
        self.assertIn("empty or reversed hazard interval", semantic_errors(wrong))

    def test_equal_epoch_endpoints_do_not_create_a_known_interval(self):
        wrong = self.changed("hazard_extent")
        row = wrong["tables"]["hazard_extent"]["rows"][0]
        row["observed_end"] = row["observed_start"]
        row["source_time_fields"]["end_raw"] = row["source_time_fields"]["start_raw"]
        self.assertIn("empty or reversed hazard interval", semantic_errors(wrong))

    def test_cloud_or_no_data_is_not_dry(self):
        row = self.row("hazard_extent"); row.update(quality_status="no_data", observation_state="dry")
        self.rejected("hazard_extent", row)

    def test_aep_probability_and_hazard_asset_boundary(self):
        row = self.row("hazard_extent"); row["annual_exceedance_probability"] = 1.1
        self.rejected("hazard_extent", row)
        row = self.row("hazard_extent"); row.update(geometry=None, geometry_status="missing", raster_asset_id=None)
        self.rejected("hazard_extent", row)

    def test_unknown_fire_type_cannot_be_inferred_from_name(self):
        wrong = self.changed("hazard_extent", fire_type_raw="Unknown", fire_type="bushfire")
        self.assertIn("unknown fire type was inferred from another label", semantic_errors(wrong))

    def test_hhmm_duration_is_8460_seconds(self):
        self.assertEqual(explicit_duration("02:21", "hh:mm"), 8460)
        self.assertIn("empty or negative outage interval", semantic_errors(self.changed("outage_event", end_at="2026-06-30T23:00:00Z")))

    def test_untagged_2_dot_21_stays_ambiguous(self):
        self.assertIsNone(explicit_duration("2.21", "ambiguous"))
        row = self.row("outage_event"); row.update(reported_duration_raw="2.21", reported_duration_format="ambiguous")
        self.rejected("outage_event", row)

    def test_service_count_missingness_is_per_service(self):
        row = self.row("outage_event"); row["affected_service_counts"][0]["count"] = 0
        self.rejected("outage_event", row)

    def test_source_offset_is_retained_and_duration_uses_utc(self):
        row = self.row("outage_event")
        self.assertEqual(utc(row["source_start_raw"]), utc(row["start_at"]))
        self.assertEqual((utc(row["source_end_raw"]) - utc(row["source_start_raw"])).total_seconds(), 8460)
        self.assertEqual(row["source_start_utc_offset"], "+10:00")

    def test_coarse_area_is_not_exact_outage_footprint(self):
        row = self.row("outage_event"); row["geometry"] = self.row("hazard_extent")["geometry"]
        self.rejected("outage_event", row)
        row["geometry"] = None; row["all_premises_affected_verified"] = True
        self.rejected("outage_event", row)

    def test_two_provider_records_keep_one_documented_common_event(self):
        rows = self.fixture["tables"]["outage_event"]["rows"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len({r["common_event_id"] for r in rows}), 1)
        row = deepcopy(rows[0]); row["common_event_evidence_url"] = None
        self.rejected("outage_event", row)

    def test_assumed_and_known_links_need_their_own_provenance(self):
        row = self.row("infrastructure_dependency"); row["assumption_set_id"] = None
        self.rejected("infrastructure_dependency", row)
        row = self.row("infrastructure_dependency"); row["evidence_state"] = "known"
        self.rejected("infrastructure_dependency", row)

    def test_group_logic_is_consistent_within_a_required_group(self):
        wrong = deepcopy(self.fixture)
        wrong["tables"]["infrastructure_dependency"]["rows"][4]["group_rule"] = "all_of"
        self.assertIn("inconsistent dependency-group rule or completeness", semantic_errors(wrong))

    def test_three_valued_required_groups_do_not_invent_missing_links(self):
        self.assertIs(group_truth([True, None], "any_of", False), True)
        self.assertIsNone(group_truth([False], "any_of", False))
        self.assertIs(group_truth([False, None], "all_of", False), False)
        self.assertIsNone(group_truth([True], "all_of", False))
        self.assertIs(dependency_truth([{"required":True,"rule":"all_of","complete":True,"members":[True]},
                                       {"required":True,"rule":"any_of","complete":True,"members":[False,False]}]), False)

    def test_typed_facility_edge_requires_exact_version(self):
        row = self.row("infrastructure_dependency"); row.update(upstream_asset_type="facility", upstream_asset_id="FAC-SYN-DISASTER", upstream_asset_version=None)
        self.rejected("infrastructure_dependency", row)

    def test_backup_durations_and_conditional_person_hours(self):
        self.assertEqual(backup_window(36000, 14400, 14400), (21600, 21600))
        self.assertEqual(backup_window(28800, 43200, 43200), (0, 0))
        self.assertEqual(backup_window(57600, 43200, 43200), (14400, 14400))
        self.assertEqual(Decimal(75) * 14400 / 3600, 300)
        with self.assertRaises(ValueError): backup_window(36000, 43200, 14400)

    def test_edge_removal_does_not_improve_same_static_route(self):
        row = self.row("isolation_scenario"); row["mean_route_change_s"] = -1
        self.rejected("isolation_scenario", row)

    def test_vulnerability_groups_are_not_disjoint_people(self):
        self.assertEqual(union_bounds(40, [20, 30]), (30, 40))
        self.assertNotEqual(sum([20, 30]), union_bounds(40, [20, 30])[1])

    def test_raster_mask_contract_keeps_half_the_support_unknown(self):
        categories = ["wet", "dry", "cloud", "no_data"]
        self.assertEqual(sum(x == "wet" for x in categories) / len(categories), .25)
        self.assertEqual(sum(x in ["cloud", "no_data"] for x in categories) / len(categories), .5)
        valid = [x for x in categories if x in ["wet", "dry"]]
        self.assertEqual(sum(x == "wet" for x in valid) / len(valid), .5)

    def test_input_permutation_preserves_bounds(self):
        populations = dict(reversed(list(self.expected["population"].items())))
        self.assertEqual(bounds(populations, {"X": True, "Y": None, "Z": False}, {"X": False, "Y": True, "Z": False}), self.expected["incomplete"])
        fixture = deepcopy(self.fixture)
        for table in fixture["tables"].values(): table["rows"].reverse()
        self.assertEqual(semantic_errors(fixture), [])


if __name__ == "__main__":
    unittest.main()
