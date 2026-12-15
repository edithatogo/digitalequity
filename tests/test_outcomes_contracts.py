"""Independent Track 06 contract and arithmetic oracles; no estimator is fitted."""
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import struct
import unittest

from tools.check_contracts import contract, validate_bundle

ROOT = Path(__file__).resolve().parents[1]
OWNED = ("outcome_panel", "exposure_panel", "event_study_estimate")
IDENTITY = ("outcome_id", "outcome_definition_version", "measure_type", "subgroup_id")
AREA = ("area_type", "area_code", "geography_version")


def read(path):
    return json.loads(Path(path).read_text())


def instant(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def typed_bytes(value):
    """Independent implementation of the shared typed hash encoding."""
    def encode(item):
        if item is None:
            return b"n"
        if isinstance(item, bool):
            return b"t" if item else b"f"
        if isinstance(item, str):
            raw = item.encode()
            return b"s" + str(len(raw)).encode() + b":" + raw
        if isinstance(item, int):
            if not -(1 << 63) <= item < (1 << 64):
                raise ValueError("integer exceeds exact hash domain")
            return b"i" + str(item).encode() + b";"
        if isinstance(item, float):
            if not math.isfinite(item):
                raise ValueError("nonfinite hash number")
            return b"d" + struct.pack(">d", item).hex().encode() + b";"
        if isinstance(item, list):
            return b"a" + str(len(item)).encode() + b"[" + b"".join(encode(v) for v in item) + b"]"
        if isinstance(item, dict):
            return b"o" + str(len(item)).encode() + b"{" + b"".join(encode(k) + encode(item[k]) for k in sorted(item)) + b"}"
        raise TypeError("unsupported hash value")
    return b"dhe-typed-json-f64-v1\n" + encode(value)


def scope_id(definition):
    normalized = deepcopy(definition)
    normalized["members"].sort(key=typed_bytes)
    return "outcomes-scope:" + hashlib.sha256(typed_bytes(normalized)).hexdigest()


def errors(bundle):
    result = validate_bundle(bundle)
    if result:
        return result
    tables = {name: table["rows"] for name, table in bundle["tables"].items()}
    runs = {r["run_id"]: r for r in tables.get("run_manifest", [])}
    sources = {r["source_release_id"]: r for r in tables.get("source_release", [])}
    interventions = {r["intervention_id"]: r for r in tables.get("intervention", [])}
    outcomes = tables.get("outcome_panel", [])

    def require(condition, reason):
        if not condition:
            result.append(reason)

    base_validator, _ = contract()
    manifest_validator = base_validator.evolve(schema={"$defs": base_validator.schema["$defs"], "$ref": "#/$defs/outcomes_contract_manifest"})
    for run in runs.values():
        block = run["parameters"].get("outcomes_contracts")
        if block is None:
            continue
        shape = list(manifest_validator.iter_errors(block))
        if shape:
            result += [str(item) for item in shape]
            continue
        scopes = {item["network_scope_id"]: item for item in block["network_scopes"]}
        require(len(scopes) == len(block["network_scopes"]), "duplicate network scope")
        for item in block["network_scopes"]:
            definition = item["definition"]
            require(item["network_scope_id"] == scope_id(definition), "immutable scope membership hash")
            members = definition["members"]
            if definition["scope_status"] == "not_assessed":
                require(not members and definition["aggregation_rule"] == "not_assessed" and definition["retail_wholesale_eligibility"] == "unknown", "unassessed scope")
            else:
                require(bool(members) and definition["aggregation_rule"] != "not_assessed", "assessed scope members")
                if definition["aggregation_rule"] == "single_member":
                    require(len(members) == 1, "single-member scope")
            for member in members:
                require(member["source_release_id"] in {v["source_release_id"] for v in run["inputs"]}, "scope input absent")
                require(any(all(row.get(k) == v for k, v in member.items()) for row in tables.get("coverage_prediction", [])), "exact footprint member absent")
        definitions = {item["exposure_definition_version"]: item for item in block["exposure_definitions"]}
        require(len(definitions) == len(block["exposure_definitions"]), "duplicate exposure definition")
        for item in definitions.values():
            require(instant(item["study_start"]) < instant(item["study_end"]), "nonempty study window")
            if item["intensity_minimum"] is not None and item["intensity_maximum"] is not None:
                require(item["intensity_minimum"] <= item["intensity_maximum"], "intensity range")
        designs = {item["design_id"]: item for item in block["designs"]}
        require(len(designs) == len(block["designs"]), "duplicate design")
        for item in designs.values():
            d = item["definition"]
            require(item["design_id"] == d["design_id"], "design registration identity")
            require(d["network_scope_id"] in scopes and d["exposure_definition_version"] in definitions, "design references")
            require(bool(run["parameters"].get("design", {}).get("path")) and item["design_manifest_sha256"] == run["parameters"].get("design", {}).get("sha256"), "external design bytes")
    if result:
        return sorted(result)

    def feature_sources(row, run):
        hashes = row["feature_source_hashes"]
        expected = {r["source_release_id"]: r["sha256"] for r in run["inputs"]}
        actual = {r["source_release_id"]: r["sha256"] for r in hashes}
        require(len(actual) == len(hashes) and actual == expected, "exact contributing source set")

    def bounds(row, lower, upper):
        lo, hi = row[lower], row[upper]
        if lo is not None and hi is not None:
            require(lo <= hi, "reversed bounds")

    for table in ("outcome_panel", "exposure_panel"):
        for row in tables.get(table, []):
            require(instant(row["period_start"]) < instant(row["period_end"]), "nonempty half-open period")
    for row in outcomes:
        require(row["native_support"] == "/".join(row[k] for k in AREA), "native outcome support")
        suppressed = any(row[k] == "suppressed" for k in row if k.endswith("_status"))
        require(not suppressed or bool(row["suppression_reason"]), "suppression reason")
        for field in ("numerator", "denominator"):
            if row[field] is not None and row[f"{field}_status"] == "observed":
                require(Decimal(str(row[field])) % 1 == 0, "observed event/person count is integral")
        if row["measure_type"] == "count" and row["value"] is not None and row["value_status"] == "observed":
            require(Decimal(str(row["value"])) % 1 == 0, "observed count is integral")
        standardised = row["measure_type"] in ("direct_standardised_rate", "indirect_standardised_rate", "standardised_ratio")
        require(not standardised or row["reference_population_id"] is not None, "standard population required")
        if row["measure_type"] in ("crude_rate", "proportion") and row["value"] is not None:
            require(row["rate_multiplier"] is not None and row["rate_multiplier"] > 0, "rate multiplier")
            if row["denominator"] is not None:
                require(row["denominator"] > 0, "positive rate denominator")
                if row["numerator"] is not None and row["rate_multiplier"] is not None:
                    # Published rounded rates are not recomputed: the contract
                    # only checks physical bounds and keeps source definitions.
                    require(row["numerator"] >= 0, "nonnegative rate numerator")
        bounds(row, "interval_lower", "interval_upper")
    for i, left in enumerate(outcomes):
        for right in outcomes[i + 1:]:
            keys = ("source_release_id", "area_type", "area_code", *IDENTITY)
            if all(left[k] == right[k] for k in keys):
                overlap = max(instant(left["period_start"]), instant(right["period_start"])) < min(instant(left["period_end"]), instant(right["period_end"]))
                if overlap:
                    require(left["geography_version"] == right["geography_version"], "hidden boundary edition collision")
                    require(all(r["window_dependency"] == "overlapping" and r["observation_window_type"] in ("rolling", "multi_year") for r in (left, right)), "overlapping annual observations")
    for row in tables.get("exposure_panel", []):
        run = runs[row["run_id"]]
        block = run["parameters"].get("outcomes_contracts", {})
        definition = next((d for d in block.get("exposure_definitions", []) if d["exposure_definition_version"] == row["exposure_definition_version"]), None)
        require(definition is not None, "exposure definition absent")
        scopes = {s["network_scope_id"]: s for s in block.get("network_scopes", [])}
        require(row["network_scope_id"] in scopes, "network scope absent")
        feature_sources(row, run)
        if definition is not None:
            require(instant(definition["study_start"]) <= instant(row["period_start"]) < instant(row["period_end"]) <= instant(definition["study_end"]), "frozen study window")
            require(row["intensity_unit"] == definition["intensity_unit"], "exposure units")
            for field in ("intensity", "intensity_lower", "intensity_upper"):
                if row[field] is not None:
                    require(definition["intensity_minimum"] is None or row[field] >= definition["intensity_minimum"], "intensity minimum")
                    require(definition["intensity_maximum"] is None or row[field] <= definition["intensity_maximum"], "intensity maximum")
        bounds(row, "intensity_lower", "intensity_upper")
        if row["eligible_population_persons"] is not None and row["unevaluated_population_persons"] is not None:
            require(row["unevaluated_population_persons"] <= row["eligible_population_persons"], "population denominator")
        lower, upper = row["treatment_date_lower"], row["treatment_date_upper"]
        require((row["cohort_status"] in ("observed", "estimated")) == (row["treatment_cohort_id"] is not None), "cohort status")
        require((lower is None) == (upper is None), "partial event interval")
        actual = []
        for identity in row["intervention_ids"]:
            intervention = interventions.get(identity)
            require(intervention is not None, "linked intervention absent")
            if intervention is None:
                continue
            candidates = []
            for event in ("service_start", "commissioned"):
                if intervention[event + "_date"] is not None:
                    start = instant(intervention[event + "_date"] + "T00:00:00Z")
                    candidates.append((start, start + timedelta(days=1)))
                candidates += [(instant(v["start"] + "T00:00:00Z"), instant(v["end"] + "T00:00:00Z")) for v in intervention["date_intervals"] if v["event"] == event]
                if candidates:
                    break
            actual += candidates
        if lower is not None and upper is not None:
            require(instant(lower) < instant(upper), "nonempty event interval")
            require(bool(actual) and instant(lower) == min(v[0] for v in actual) and instant(upper) == min(v[1] for v in actual), "actual commissioning evidence")
        if row["treatment_status"] in ("treated", "not_yet_treated"):
            require(lower is not None and upper is not None and bool(actual), "funding is not commissioning")
            if lower is not None and upper is not None:
                if row["treatment_status"] == "treated":
                    require(instant(upper) <= instant(row["period_end"]), "future event cannot be treated")
                else:
                    require(instant(lower) >= instant(row["period_end"]), "past event cannot be not-yet-treated")
        if row["treatment_status"] == "unknown":
            require(row["intensity"] is None and row["treatment_cohort_id"] is None and row["comparison_eligible"] is not True, "unknown treatment is not zero or a valid control")
        if row["treatment_status"] == "study_never_treated" and definition is not None:
            require(row["treatment_cohort_id"] is None and row["cohort_status"] == "not_applicable", "never-treated cohort is absent")
            require(all(v[0] >= instant(definition["study_end"]) for v in actual), "never-treated cannot hide a study-period event")
    for row in tables.get("event_study_estimate", []):
        run = runs[row["run_id"]]
        block = run["parameters"].get("outcomes_contracts", {})
        design = next((d for d in block.get("designs", []) if d["design_id"] == row["design_id"]), None)
        require(design is not None, "design absent")
        feature_sources(row, run)
        if design is None:
            continue
        d = design["definition"]
        require(design["design_manifest_sha256"] == row["design_manifest_sha256"] == run["parameters"].get("design", {}).get("sha256"), "external design hash binding")
        require(all(row[k] == d[k] for k in (*IDENTITY, "area_type", "geography_version", "estimand_id", "event_time_unit")), "design outcome identity")
        candidates = [r for r in outcomes if all(r[k] == d[k] for k in (*IDENTITY, "area_type", "geography_version"))]
        require(bool(candidates), "exact native outcome panel absent")
        unique_units = {tuple(r[k] for k in AREA) for r in candidates}
        if row["n_units"] is not None:
            require(row["n_units"] <= len(unique_units), "repeated rows cannot inflate unit count")
        if row["n_clusters"] is not None and row["n_units"] is not None:
            require(row["n_clusters"] <= row["n_units"], "cluster count exceeds units")
        exposure_rows = [r for r in tables.get("exposure_panel", []) if all(r[k] == d[k] for k in ("area_type", "geography_version", "network_scope_id", "exposure_definition_version"))]
        cohorts = {r["treatment_cohort_id"] for r in exposure_rows if r["treatment_cohort_id"] is not None}
        if row["n_cohorts"] is not None:
            require(row["n_cohorts"] <= len(cohorts), "repeated exposure rows cannot inflate cohort count")
        if d["qualification_kind"] == "production":
            require(d["minimum_pre_periods"] >= 3 and d["minimum_post_periods"] >= 2, "production windows cannot inherit toy qualification")
        if row["assessment_status"] != "identified_under_assumptions":
            require(all(row[k] is None for k in ("effect", "standard_error", "interval_lower", "interval_upper", "interval_level")), "causal fields without identification")
        else:
            require(run["command"] == "dhe run outcomes-estimate --offline", "actual estimator producer required")
            require(row["estimator_name"] == "moderndid.att_gt" and row["estimator_version"] == "0.4.1", "qualified estimator identity")
            require(row["diagnostics_receipt_uri"] == "outcomes-diagnostics.json" and row["validation_receipt_uri"] == "outcomes-eligibility.json", "actual eligibility and diagnostics artifacts required")
            require(d["qualification_kind"] == "production", "toy arithmetic is not inference")
        bounds(row, "interval_lower", "interval_upper")
    return sorted(result)


class OutcomesContracts(unittest.TestCase):
    def setUp(self):
        self.bundle = read(ROOT / "fixtures/outcomes/minimal.json")

    def errors(self, bundle):
        return errors(bundle)

    def accepted(self):
        self.assertEqual(self.errors(self.bundle), [])

    def rejected(self):
        self.assertTrue(self.errors(self.bundle))

    def row(self, table, index=0):
        return self.bundle["tables"][table]["rows"][index]

    def test_fixture_is_valid_but_does_not_claim_an_effect(self):
        self.accepted()
        self.assertIsNone(self.row("event_study_estimate")["effect"])

    def test_owns_only_three_nonspatial_tables(self):
        catalogue = read(ROOT / "contracts/track-06/0.1.0/catalogue.json")["tables"]
        self.assertEqual(set(catalogue), set(OWNED))
        self.assertTrue(all("geometry_type" not in row for row in catalogue.values()))

    def test_integral_decimal_period_counts_have_integer_semantics(self):
        design = self.row("run_manifest")["parameters"]["outcomes_contracts"]["designs"][0]["definition"]
        design.update(minimum_pre_periods=3.0, minimum_post_periods=2.0)
        self.accepted()

    def test_integral_decimal_support_counts_have_integer_semantics(self):
        self.row("event_study_estimate").update(n_units=3.0, n_clusters=3.0, n_cohorts=2.0)
        self.accepted()

    def test_integral_decimal_units_cannot_bypass_support_bound(self):
        self.row("event_study_estimate")["n_units"] = 1000.0
        self.rejected()

    def test_integral_decimal_clusters_cannot_bypass_support_bound(self):
        self.row("event_study_estimate")["n_clusters"] = 4.0
        self.rejected()

    def test_integral_decimal_cohorts_cannot_bypass_support_bound(self):
        self.row("event_study_estimate")["n_cohorts"] = 3.0
        self.rejected()

    def test_each_nullable_numeric_has_its_own_status(self):
        row = self.row("outcome_panel")
        row.update(numerator=None, numerator_status="suppressed", suppression_reason="n.p.")
        self.accepted()
        self.assertEqual(row["value"], 100)
        row["numerator"] = 0
        self.rejected()

    def test_suppression_requires_documented_reason(self):
        self.row("outcome_panel").update(value=None, value_status="suppressed")
        self.rejected()

    def test_unavailable_variance_is_not_zero(self):
        self.row("outcome_panel")["variance"] = 0
        self.rejected()

    def test_each_published_interval_bound_retains_its_own_status(self):
        self.row("outcome_panel").update(interval_lower=90, interval_lower_status="observed")
        self.accepted()

    def test_source_only_outcomes_need_no_estimator_manifest(self):
        del self.bundle["tables"]["event_study_estimate"]
        del self.bundle["tables"]["exposure_panel"]
        del self.row("run_manifest")["parameters"]["outcomes_contracts"]
        self.accepted()

    def test_scope_membership_cannot_change_under_the_same_identifier(self):
        self.row("run_manifest")["parameters"]["outcomes_contracts"]["network_scopes"][0]["definition"]["scope_version"] = "changed"
        self.rejected()

    def test_duplicate_manifest_definitions_reject(self):
        definitions = self.row("run_manifest")["parameters"]["outcomes_contracts"]["exposure_definitions"]
        definitions.append(deepcopy(definitions[0]))
        self.rejected()

    def test_unknown_manifest_keys_reject(self):
        self.row("run_manifest")["parameters"]["outcomes_contracts"]["qualified"] = True
        self.rejected()

    def test_exposure_cannot_extend_the_frozen_study_window(self):
        self.row("exposure_panel")["period_start"] = "2017-01-01T00:00:00Z"
        self.rejected()

    def test_cohort_status_cannot_hide_an_observed_identifier(self):
        self.row("exposure_panel", 4)["cohort_status"] = "unknown"
        self.rejected()

    def test_fractional_observed_event_counts_reject(self):
        self.row("outcome_panel")["numerator"] = 80.5
        self.rejected()

    def test_fractional_estimated_counts_remain_estimates(self):
        self.row("outcome_panel").update(numerator=80.5, numerator_status="estimated")
        self.accepted()

    def test_standardised_rate_needs_reference_population(self):
        self.row("outcome_panel")["measure_type"] = "direct_standardised_rate"
        self.rejected()

    def test_standardised_rate_is_not_recomputed_as_crude(self):
        self.row("outcome_panel").update(measure_type="direct_standardised_rate", reference_population_id="synthetic_standard_2001", value=123.45)
        self.accepted()

    def test_zero_rate_denominator_rejects(self):
        self.row("outcome_panel")["denominator"] = 0
        self.rejected()

    def test_empty_or_reversed_window_rejects(self):
        row = self.row("outcome_panel")
        row["period_end"] = row["period_start"]
        self.rejected()

    def test_duplicate_outcome_key_rejects(self):
        self.bundle["tables"]["outcome_panel"]["rows"].append(deepcopy(self.row("outcome_panel")))
        self.rejected()

    def test_different_subgroups_and_definitions_have_distinct_keys(self):
        extra = deepcopy(self.row("outcome_panel"))
        extra["subgroup_id"] = "female_v1"
        self.bundle["tables"]["outcome_panel"]["rows"].append(extra)
        extra = deepcopy(extra)
        extra["outcome_definition_version"] = "changed_case_definition_v2"
        self.bundle["tables"]["outcome_panel"]["rows"].append(extra)
        self.accepted()

    def test_downscaled_native_support_label_rejects(self):
        self.row("outcome_panel")["native_support"] = "SA2/00001/ASGS2021"
        self.rejected()

    def test_hidden_boundary_edition_collision_rejects(self):
        area = deepcopy(self.row("area"))
        area["geography_version"] = "ASGS2016"
        self.bundle["tables"]["area"]["rows"].append(area)
        other = deepcopy(self.row("outcome_panel"))
        other.update(geography_version="ASGS2016", native_support="SA3/00001/ASGS2016")
        self.bundle["tables"]["outcome_panel"]["rows"].append(other)
        self.rejected()

    def test_overlapping_windows_cannot_be_independent_annual_values(self):
        self.row("outcome_panel", 1)["period_start"] = "2018-07-01T00:00:00Z"
        self.row("outcome_panel", 1)["period_end"] = "2019-07-01T00:00:00Z"
        self.rejected()

    def test_explicit_overlapping_source_windows_are_preserved(self):
        for i in (0, 1):
            self.row("outcome_panel", i).update(observation_window_type="rolling", window_dependency="overlapping", period_type="interval")
        self.row("outcome_panel", 1)["period_start"] = "2018-07-01T00:00:00Z"
        self.row("outcome_panel", 1)["period_end"] = "2019-07-01T00:00:00Z"
        self.accepted()

    def test_funding_is_not_an_actual_live_date(self):
        self.row("intervention").update(status="funded", commissioned_date=None, service_start_date=None)
        self.rejected()

    def test_interval_censored_service_dates_are_retained(self):
        self.row("intervention").update(commissioned_date=None, service_start_date=None, date_precision="year", date_intervals=[{"event":"service_start", "start":"2020-01-01", "end":"2021-01-01", "date_precision":"year"}])
        for row in self.bundle["tables"]["exposure_panel"]["rows"]:
            if row["intervention_ids"] == ["OUTCOME-A"]:
                row.update(treatment_date_upper="2021-01-01T00:00:00Z", treatment_date_precision="year", cohort_status="estimated")
        self.accepted()

    def test_source_date_interval_cannot_be_narrowed_silently(self):
        self.row("intervention").update(commissioned_date=None, service_start_date=None, date_precision="year", date_intervals=[{"event":"service_start", "start":"2020-01-01", "end":"2021-01-01", "date_precision":"year"}])
        self.rejected()

    def test_category_only_change_cannot_create_commissioning(self):
        row = self.row("exposure_panel")
        row.update(treatment_status="treated", intensity=1, coverage_regime="acma_2026", treatment_cohort_id="2018", cohort_status="observed")
        self.rejected()

    def test_unknown_exposure_is_not_zero(self):
        self.row("exposure_panel").update(treatment_status="unknown", cohort_status="unknown", comparison_eligible=None)
        self.rejected()

    def test_unknown_exposure_remains_a_valid_unavailable_result(self):
        self.row("exposure_panel").update(treatment_status="unknown", intensity=None, intensity_status="unknown", cohort_status="unknown", comparison_eligible=None)
        self.accepted()

    def test_exposure_intensity_obeys_its_definition(self):
        self.row("exposure_panel")["intensity"] = 2
        self.rejected()

    def test_unevaluated_population_cannot_exceed_denominator(self):
        self.row("exposure_panel")["unevaluated_population_persons"] = 100001
        self.rejected()

    def test_source_hash_or_run_membership_cannot_be_changed(self):
        self.row("exposure_panel")["feature_source_hashes"][0]["sha256"] = "0" * 64
        self.rejected()

    def test_missing_native_foreign_key_rejects(self):
        self.row("outcome_panel")["area_code"] = "99999"
        self.rejected()

    def test_nonestimable_causal_effect_must_be_null(self):
        self.row("event_study_estimate").update(effect=-5, effect_status="estimated")
        self.rejected()

    def test_caller_identification_label_is_not_a_producer(self):
        self.row("event_study_estimate").update(assessment_status="identified_under_assumptions", effect=-5, effect_status="estimated", estimator_name="moderndid.att_gt", estimator_version="0.4.1", validation_receipt_uri="outcomes-eligibility.json", diagnostics_receipt_uri="outcomes-diagnostics.json")
        self.rejected()

    def test_estimate_definition_and_subgroup_cannot_drift(self):
        self.row("event_study_estimate")["subgroup_id"] = "female_v1"
        self.rejected()

    def test_external_design_hash_must_match(self):
        self.row("event_study_estimate")["design_manifest_sha256"] = "0" * 64
        self.rejected()

    def test_n_units_is_not_number_of_panel_rows(self):
        self.row("event_study_estimate")["n_units"] = 12
        self.rejected()

    def test_cluster_count_is_bounded_by_independent_units(self):
        self.row("event_study_estimate")["n_clusters"] = 4
        self.rejected()

    def test_production_gate_cannot_use_tiny_fixture_windows(self):
        self.row("run_manifest")["parameters"]["outcomes_contracts"]["designs"][0]["definition"]["minimum_pre_periods"] = 2
        self.rejected()

    def test_known_att_values_are_independent_hand_oracles(self):
        fixture = read(ROOT / "fixtures/outcomes/numerical-reference.json")
        groups = {r["unit"]: r for r in fixture["groups"]}
        effects = []
        for expected in fixture["expected_group_time_att"]:
            group, t = groups[expected["cohort"]], expected["time"]
            baseline = group["cohort"] - 1
            effect = (Decimal(group["values"][t]) - Decimal(group["values"][baseline])) - (Decimal(groups["C"]["values"][t]) - Decimal(groups["C"]["values"][baseline]))
            self.assertEqual(effect, Decimal(expected["effect"]))
            if t == group["cohort"]:
                effects.append(effect)
        self.assertEqual(sum(effects) / len(effects), Decimal(-6))
        self.assertFalse(fixture["production_inference_qualified"])
        self.assertFalse(fixture["production_window_gate"]["tiny_fixture_satisfies_gate"])

    def test_enlarged_window_fixture_is_separate_from_arithmetic(self):
        fixture = read(ROOT / "fixtures/outcomes/window-reference.json")
        for unit in {r["unit_id"] for r in fixture["rows"]}:
            rows = [r for r in fixture["rows"] if r["unit_id"] == unit]
            cohort = rows[0]["cohort"]
            if cohort is None:
                continue
            self.assertGreaterEqual(sum(r["time"] < cohort for r in rows), 3)
            self.assertGreaterEqual(sum(r["time"] >= cohort for r in rows), 2)
        self.assertFalse(fixture["production_inference_qualified"])


if __name__ == "__main__":
    unittest.main()
