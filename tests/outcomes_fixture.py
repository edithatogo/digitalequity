"""Authored 30-unit, ten-period synthetic native panel for method qualification.

This is a source generator, not an estimator. Distinct native polygons, explicit
operational events and a hashed complete inventory enter the ordinary offline
panel producer. No empirical outcome, commissioning event or person is implied.
"""
from __future__ import annotations
import copy
import importlib.util
import math
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("outcomes_import_fixtures", ROOT / "tests/qualify_outcomes_import.py")
_shared = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_shared)
read, save, receipt, reference, polygon, scope_id = (_shared.read, _shared.save,
    _shared.receipt, _shared.reference, _shared.polygon, _shared.scope_id)


def source_value(unit_index, period_index):
    """The prespecified DGP; callers qualify estimation with separate arithmetic."""
    i, t = unit_index, period_index
    noise = 0.7 * math.sin((i + 1) * (t + 1) * 0.37) + 0.2 * math.cos((i + 3) * (t + 2) * 0.19)
    effect = 0.0
    if i < 10 and t >= 4:
        effect = (-5 if t == 4 else -8) - 0.1 * (i % 10)
    elif 10 <= i < 20 and t >= 5:
        effect = (-7 if t == 5 else -9) - 0.1 * (i % 10)
    return 100 + i + 10 * t + noise + effect


def build_panel_job(directory: Path):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    template = read(ROOT / "fixtures/contracts/minimal.json")
    outcome_template = read(ROOT / "fixtures/outcomes/minimal.json")["tables"]["outcome_panel"]["rows"][0]
    area_codes = [str(91000 + i) for i in range(30)]
    areas, interventions, outcomes = [], [], []
    for i, code in enumerate(area_codes):
        x, y = 145.0 + (i % 6) * 0.03, -17.0 + (i // 6) * 0.03
        area = copy.deepcopy(template["tables"]["area"]["rows"][0])
        area.update(source_release_id="synthetic-authored", run_id=None, area_type="SA3", area_code=code,
            area_name="Synthetic independent assignment unit " + str(i), geography_version="ASGS2021",
            valid_from="2021-07-01", valid_to="2026-07-01", geometry=polygon(x, y),
            boundary_version="synthetic-production-support-v1")
        areas.append(area)
        if i < 20:
            event = copy.deepcopy(template["tables"]["intervention"]["rows"][0])
            event.update(source_release_id="synthetic-authored", run_id=None, intervention_id="synthetic-production-event-" + str(i),
                operator_id="SYNTHETIC-MNO", status="operational", award_date="2010-01-01",
                service_start_date="2014-07-02" if i < 10 else "2015-07-02", commissioned_date=None,
                funded_site_id="synthetic-production-funded-" + str(i), date_precision="day",
                geometry=struct.pack("<BIdd", 1, 1, x + 0.005, y + 0.005).hex())
            interventions.append(event)
        for t in range(10):
            row = copy.deepcopy(outcome_template)
            row.update(source_release_id="synthetic-authored", run_id=None, area_type="SA3", area_code=code,
                geography_version="ASGS2021", outcome_id="synthetic_native_rate", outcome_definition_version="synthetic-native-rate-v1",
                measure_type="crude_rate", subgroup_id="all_persons", period_start=f"{2010+t}-07-01T00:00:00Z",
                period_end=f"{2011+t}-07-01T00:00:00Z", period_type="financial_year", date_precision="year",
                source_period_label=f"{2010+t}–{str(2011+t)[-2:]}", observation_window_type="annual", window_dependency="nonoverlapping",
                value=source_value(i,t), value_status="estimated", value_unit="synthetic_events_per_100000_persons",
                numerator=None, numerator_status="unknown", numerator_unit="synthetic_events",
                denominator=100000.0, denominator_status="observed", denominator_unit="persons",
                rate_multiplier=100000.0, rate_multiplier_status="observed", reference_population_id=None,
                item_definition_version="synthetic-generating-process-v1", native_support=f"SA3/{code}/ASGS2021",
                source_revision="authored-production-qualification-v1", suppression_reason=None,
                variance=None, variance_status="unknown", interval_lower=None, interval_lower_status="unknown",
                interval_upper=None, interval_upper_status="unknown", interval_level=None, interval_level_status="unknown",
                uncertainty_type="synthetic_generation_not_published_variance",
                source_record={"synthetic":True,"unit_index":i,"period_index":t,"assignment_cluster_id":code})
            outcomes.append(row)
    domain = copy.deepcopy(template["tables"]["coverage_domain"]["rows"][0])
    domain.update(source_release_id="synthetic-authored", run_id=None, operator_id="SYNTHETIC-MNO", footprint_id="SYNTHETIC-PRODUCTION-FOOTPRINT",
        coverage_domain_id="SYNTHETIC-PRODUCTION-DOMAIN", observed_start="2010-07-01T00:00:00Z", observed_end="2020-07-01T00:00:00Z",
        geometry=polygon(145.0, width=0.18))
    coverage = copy.deepcopy(template["tables"]["coverage_prediction"]["rows"][0])
    coverage.update(source_release_id="synthetic-authored", run_id=None, operator_id="SYNTHETIC-MNO", host_network_id="SYNTHETIC-MNO",
        footprint_id="SYNTHETIC-PRODUCTION-FOOTPRINT", coverage_domain_id=domain["coverage_domain_id"],
        coverage_feature_id="SYNTHETIC-PRODUCTION-COVERAGE", coverage_regime="carrier_legacy", original_label="Synthetic declared footprint",
        standard_tier=None, map_reference_date="2010-07-01", publication_date="2010-07-01", geometry=domain["geometry"])
    tables = {name:{"rows":rows,"geo":copy.deepcopy(template["tables"][name]["geo"])}
              for name,rows in [("area",areas),("intervention",interventions),("coverage_prediction",[coverage]),("coverage_domain",[domain])]}
    tables["outcome_panel"] = {"rows":outcomes}
    original = directory / "synthetic-original.json"
    save(original,{"synthetic":True,"generation":"outcomes_fixture.source_value v1","native_source_tables":tables})
    source = receipt(original,"production-support",crs="EPSG:7844")
    source.update(observed_start="2010-07-01T00:00:00Z",observed_end="2020-07-01T00:00:00Z",
                  reference_period="Ten explicitly synthetic financial years 2010–11 through 2019–20")
    for table in tables.values():
        for row in table["rows"]:row["source_release_id"]=source["source_release_id"]
    tables["source_release"]={"rows":[source]}
    bundle=directory / "source-bundle.json"
    save(bundle,{"schema_version":"0.1.0","bundle_kind":"canonical","tables":tables})
    member={k:coverage[k] for k in ["source_release_id","operator_id","host_network_id","footprint_id","technology","service_type"]}
    scope={"scope_version":"synthetic-production-scope-v1","scope_status":"identified_members",
        "aggregation_rule":"single_member","retail_wholesale_eligibility":"retail","members":[member]}
    scope_identity=scope_id(scope)
    definition={"exposure_definition_version":"synthetic-production-commissioning-v1","treatment_kind":"commissioning",
        "intensity_unit":"sites","intensity_minimum":0,"intensity_maximum":1,
        "study_start":"2010-07-01T00:00:00Z","study_end":"2020-07-01T00:00:00Z"}
    inventory=directory / "complete-synthetic-inventory.json"
    save(inventory,{"schema_version":"synthetic_event_inventory_v1","area_type":"SA3","geography_version":"ASGS2021",
        "study_start":definition["study_start"],"study_end":definition["study_end"],"coverage_regime":"carrier_legacy",
        "network_scope_id":scope_identity,"units":[{"area_code":code,"inventory_status":"complete",
            "intervention_ids":["synthetic-production-event-"+str(i)] if i<20 else []} for i,code in enumerate(area_codes)]})
    inventory_receipt=receipt(inventory,"production-inventory")
    inventory_receipt.update(observed_start=definition["study_start"],observed_end=definition["study_end"],
        reference_period="Complete explicitly synthetic ten-year event inventory")
    job={"operation":"outcomes-panel","assets":[{"role":"treatment_inventory","path":str(inventory),"receipt":inventory_receipt}],
        "dependencies":[reference(bundle)],"parameters":{"outcome_selector":{"source_release_id":source["source_release_id"],
            "outcome_id":"synthetic_native_rate","outcome_definition_version":"synthetic-native-rate-v1",
            "measure_type":"crude_rate","subgroup_id":"all_persons"},
        "exposure_definition_version":definition["exposure_definition_version"],"network_scope_id":scope_identity,
        "outcomes_contracts":{"version":"0.1.0","network_scopes":[{"network_scope_id":scope_identity,"definition":scope}],
            "exposure_definitions":[definition],"designs":[]}}}
    metadata={"job":job,"area_codes":area_codes,"outcome_id":"synthetic_native_rate",
        "outcome_definition_version":"synthetic-native-rate-v1","exposure_definition_version":definition["exposure_definition_version"],
        "network_scope_id":scope_identity,"measure_type":"crude_rate","subgroup_id":"all_persons",
        "area_type":"SA3","geography_version":"ASGS2021","periods":10,"units":30,"independent_assignment_clusters":30,
        "cohorts":{"period_5":10,"period_6":10,"study_never_treated":10},"first_year":2010,
        "study_start":definition["study_start"],"study_end":definition["study_end"],"source_bundle":reference(bundle),
        "source_formula":"100+i+10*t+0.7*sin((i+1)*(t+1)*0.37)+0.2*cos((i+3)*(t+2)*0.19)+effect; i=0..29,t=0..9",
        "effect_formula":"i<10,t>=4: (-5 if t==4 else -8)-0.1*(i%10); 10<=i<20,t>=5: (-7 if t==5 else -9)-0.1*(i%10); otherwise0",
        "qualification_limit":"All rows authored synthetic. Independent native assignment units are not empirical people or communities."}
    save(directory / "panel-job.json",job)
    save(directory / "fixture-metadata.json",metadata)
    return metadata
