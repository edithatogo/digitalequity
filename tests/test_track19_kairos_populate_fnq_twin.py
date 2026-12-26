# SPDX-License-Identifier: Apache-2.0
"""Offline verification tests for TRACK-19-PR-3 kairos + populate FNQ Jasper twin."""

from __future__ import annotations

from fractions import Fraction
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import kairos_populate_fnq_twin as kp


class Track19KairosPopulateFnqTwinTests(unittest.TestCase):
    def test_scheduler_snapshots_each_submission_across_partial_runs(self) -> None:
        scheduler = kp.DeterministicCascadeScheduler(seed=42)
        event = kp.CascadeEvent(4, 0, "initial", "same", {"values": [1]})
        scheduler.schedule(event)
        event.at_ticks = 9
        event.priority = 1
        event.stage = "second"
        event.payload["values"].append(2)
        scheduler.schedule(event)
        scheduler.run(1)
        self.assertEqual(scheduler.now_ticks, 4)
        event.at_ticks = -1
        event.priority = 2**32
        event.payload["values"].append(3)
        scheduler.run(1)
        self.assertEqual(scheduler.now_ticks, 9)
        self.assertEqual([(e["at_ticks"], e["priority"], e["stage"], e["payload"])
                          for e in scheduler.event_log],
                         [(4, 0, "initial", {"values": [1]}),
                          (9, 1, "second", {"values": [1, 2]})])

    def test_scheduler_preserves_insertion_order_across_budgets(self) -> None:
        scheduler = kp.DeterministicCascadeScheduler(seed=42)
        # Force allocation order to disagree with enqueue order.
        ties = sorted([kp.CascadeEvent(20, 0, "case", str(i), {}) for i in range(4)],
                      key=id, reverse=True)
        for event in [*ties, kp.CascadeEvent(10, 2, "case", "early", {}),
                      kp.CascadeEvent(20, -1, "case", "priority", {})]:
            scheduler.schedule(event)
        scheduler.run(0)
        self.assertEqual(scheduler.stats()["pending_events"], 6)
        scheduler.run(3)
        self.assertEqual(scheduler.stats()["pending_events"], 3)
        scheduler.schedule(kp.CascadeEvent(20, 0, "case", "last", {}))
        scheduler.run()
        self.assertEqual([e["entity_id"] for e in scheduler.event_log],
                         ["early", "priority", *(e.entity_id for e in ties), "last"])
        self.assertEqual(scheduler.stats(), {"seed": 42, "now_ticks": 20,
                                             "dispatched_events": 7, "pending_events": 0})

    def test_scheduler_rejects_unrepresentable_time_priority_and_budget(self) -> None:
        scheduler = kp.DeterministicCascadeScheduler(seed=42)
        for ticks, priority in [(-1, 0), (2**64, 0), (False, 0), (0, 0.5),
                                (0, -2**31 - 1), (0, 2**31), (0, True)]:
            with self.subTest(ticks=ticks, priority=priority), self.assertRaises(ValueError):
                scheduler.schedule(kp.CascadeEvent(ticks, priority, "case", "id", {}))
        for budget in [-1, 0.5, False, 2**64]:
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                scheduler.run(budget)
        scheduler.schedule(kp.CascadeEvent(1, -2**31, "case", "id", {}))
        scheduler.schedule(kp.CascadeEvent(2**64 - 1, 2**31 - 1, "case", "id", {}))
        scheduler.run()
        with self.assertRaises(ValueError):
            scheduler.schedule(kp.CascadeEvent(1, 0, "case", "past", {}))

    @staticmethod
    def margin(name, **counts):
        return {"dimension": name,
                "categories": [{"value": k, "count": str(v)} for k, v in counts.items()]}

    def test_ipf_rejects_invalid_or_unsupported_counts_before_allocating(self):
        seed = [{"age": "child"}, {"age": "adult"}]
        margin = self.margin("age", child=1, adult=2)
        duplicate = {**margin, "categories": [margin["categories"][0]] * 3}
        cases = [
            (seed, [self.margin("age", child=1, adult=1)], ["age"], 3),
            (seed, [self.margin("age", child=0, adult=0)], ["age"], 3),
            (seed, [duplicate], ["age"], 3),
            (seed, [margin, margin], ["age"], 3),
            (seed, [margin], ["age", "age"], 3),
            (seed, [margin], ["age", "area"], 3),
            (seed, [self.margin("age", child=3)], ["age"], 3),
            (seed[:1], [margin], ["age"], 3),
            ([{}], [margin], ["age"], 3),
            (seed, [margin], ["age"], True),
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                kp.ipf_synthesize(*args, max_iterations=3)
        for options in ({"max_iterations": 0}, {"max_iterations": True},
                        {"tolerance": 0.5}, {"tolerance": Fraction(-1)}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                kp.ipf_synthesize(seed, [margin], ["age"], 3, **options)

    def test_ipf_checks_every_margin_after_a_complete_sweep(self):
        seed = [{"a": a, "b": b} for a, b in (("x", "m"), ("x", "n"), ("y", "n"))]
        counts = [self.margin("a", x=6, y=4), self.margin("b", m=2, n=8)]
        with self.assertRaisesRegex(ValueError, "converge"):
            kp.ipf_synthesize(seed, counts, ["a", "b"], 10, max_iterations=1)
        fitted = kp.ipf_synthesize(seed, counts, ["a", "b"], 10)
        self.assertEqual([r["household_count"] for r in fitted], [2, 4, 4])
        # Both marginals are supported individually, but they conflict on the diagonal.
        with self.assertRaisesRegex(ValueError, "converge"):
            kp.ipf_synthesize(seed[::2], counts, ["a", "b"], 10, max_iterations=4)
        zeros = [self.margin("a", x=10, y=0), self.margin("b", m=3, n=7)]
        rows = kp.ipf_synthesize(seed, zeros, ["a", "b"], 10, max_iterations=1)
        self.assertEqual([r["household_count"] for r in rows], [3, 7, 0])

    def test_ipf_does_not_hide_lost_support_below_absolute_tolerance(self):
        seed = [{"a": "x", "b": "m"}, {"a": "y", "b": "n"}]
        counts = [self.margin("a", x="0.000000001", y="0.999999999"),
                  self.margin("b", m=0, n=1)]
        with self.assertRaisesRegex(ValueError, "support"):
            kp.ipf_synthesize(seed, counts, ["a", "b"], 1)

    def test_ipf_preserves_declared_geography_through_cascade(self):
        def fitted(geo):
            seed = [{"a": "x", "sa3_code": "A", "geography_type": geo}]
            return kp.ipf_synthesize(seed, [self.margin("a", x=3)], ["a"], 3)

        for geo in ("ILOC", "IARE", "SA3", "SA1", "MESH_BLOCK"):
            with self.subTest(geo=geo):
                rows = fitted(geo)
                self.assertEqual(rows[0].get("geography_type"), geo)
                pop = {"epistemic_class": "modelled_scenario", "households": rows, "sa3_codes": ["A"],
                       "synthetic": True, "total_synthetic_households": 3}
                for receipt in (None, {}, {"receipt_id": "test", "signed_by": " "}):
                    result = kp.build_cascade_twin(pop, care_governance_receipt=receipt)
                    held = geo in ("ILOC", "IARE")
                    self.assertEqual(result["care_strata_count"], int(held))
                    self.assertIs(result["public_promotion_hold"], held)
                    self.assertTrue(result["strategy_matrix"])
                    self.assertTrue(all(row["care_hold"] is held for row in result["strategy_matrix"]))
        for geo in (None, "UNKNOWN", "", "IARE ", [], 2):
            with self.subTest(geo=geo), self.assertRaisesRegex(ValueError, "geography_type"):
                fitted(geo)

    def test_ipf_allocates_using_exact_remainders_and_stable_ties(self):
        seed = [{"a": "x"}, {"a": "y"}]
        for left, right, expected in (("0.49999999", "0.50000001", [0, 1]),
                                      ("0.5", "0.5", [1, 0])):
            rows = kp.ipf_synthesize(seed, [self.margin("a", x=left, y=right)], ["a"], 1)
            self.assertEqual([r["household_count"] for r in rows], expected)

    def test_household_fixture_uses_consistent_totals_for_each_area(self):
        original = kp.ipf_synthesize

        def checked(**kwargs):
            for constraint in kwargs["constraints"]:
                self.assertEqual(sum(kp.parse_exact_fraction(item["count"])
                                     for item in constraint["categories"]), kwargs["target_total"])
            return original(max_iterations=1, **kwargs)

        with mock.patch.object(kp, "ipf_synthesize", side_effect=checked):
            pop = kp.generate_fnq_population(sa3_codes=("one", "two"),
                                             households_per_sa3={"one": 137, "two": 500})
        self.assertEqual(pop["total_synthetic_households"], 637)
        for areas, sizes in (((), {}), (("a", "a"), {"a": 4}), (("a",), {"b": 2}),
                             (("a ",), {"a ": 2}), (("a", "b"), {"a": 4}),
                             (("a",), {"a": True}), (("a",), {})):
            with self.subTest(areas=areas, sizes=sizes), self.assertRaises(ValueError):
                kp.generate_fnq_population(sa3_codes=areas, households_per_sa3=sizes)

    def test_complete_cross_product_matches_independent_integer_allocation(self):
        # With one seed row for each combination the independent solution
        # is the product of the three normalized marginal shares.
        parts = (220, 130, 1050, 400), (900, 300, 400, 100), (750, 450, 500)
        denominator = 1800 * 1700 * 1700
        for n in (1, 48, 111, 500, 5209):
            with self.subTest(n=n):
                rows = kp.generate_fnq_population(sa3_codes=("A",),
                                                  households_per_sa3={"A": n})["households"]
                pairs = [divmod(n * a * b * c, denominator)
                         for a in parts[0] for b in parts[1] for c in parts[2]]
                # Count larger remainders and any earlier rows tied with each cell.
                extra = n - sum(q for q, _ in pairs)
                expected = [
                    q + (sum(other > r or (other == r and j < i)
                             for j, (_, other) in enumerate(pairs)) < extra)
                    for i, (q, r) in enumerate(pairs)]
                self.assertEqual([row["household_count"] for row in rows], expected)
                self.assertEqual(sum(expected), n)

    def test_ipf_synthesize_deterministic_and_constraints(self) -> None:
        seed = [
            {
                "age_band": "0_14",
                "household_type": "couple_family",
                "tenure": "owned_with_mortgage",
            },
            {
                "age_band": "15_24",
                "household_type": "single_parent",
                "tenure": "rented",
            },
            {
                "age_band": "25_64",
                "household_type": "couple_family",
                "tenure": "owned_outright",
            },
            {
                "age_band": "65_plus",
                "household_type": "lone_person",
                "tenure": "rented",
            },
        ]
        constraints = [
            {
                "dimension": "age_band",
                "categories": [
                    {"value": "0_14", "count": "100"},
                    {"value": "15_24", "count": "100"},
                    {"value": "25_64", "count": "100"},
                    {"value": "65_plus", "count": "100"},
                ],
            }
        ]
        result = kp.ipf_synthesize(
            seed=seed,
            constraints=constraints,
            dimensions=["age_band"],
            target_total=400,
        )
        self.assertEqual(len(result), 4)
        total = sum(r["household_count"] for r in result)
        self.assertEqual(total, 400)
        for r in result:
            self.assertEqual(r["epistemic_class"], "modelled_scenario")
            self.assertTrue(r["synthetic"])

        # Reproducibility: same inputs -> same outputs.
        result2 = kp.ipf_synthesize(
            seed=seed,
            constraints=constraints,
            dimensions=["age_band"],
            target_total=400,
        )
        self.assertEqual(result, result2)

        # Invalid inputs refused.
        with self.assertRaisesRegex(ValueError, "non-empty"):
            kp.ipf_synthesize(
                seed=[],
                constraints=constraints,
                dimensions=["age_band"],
                target_total=10,
            )

    def test_generate_fnq_population_guardrails(self) -> None:
        pop = kp.generate_fnq_population(seed=20231213)
        self.assertEqual(pop["epistemic_class"], "modelled_scenario")
        self.assertTrue(pop["synthetic"])
        self.assertGreater(pop["total_synthetic_households"], 0)
        self.assertEqual(pop["populate_pinned_revision"], kp.POPULATE_PINNED_REVISION)
        self.assertEqual(pop["populate_version"], kp.POPULATE_VERSION)
        for rec in pop["households"]:
            self.assertIn(rec["sa3_code"], kp.FNQ_SA3_CODES)
            self.assertEqual(rec["epistemic_class"], "modelled_scenario")

        # Reproducibility.
        pop2 = kp.generate_fnq_population(seed=20231213)
        self.assertEqual(
            pop["total_synthetic_households"], pop2["total_synthetic_households"]
        )

        # Invalid SA3 codes refused (empty string fails strip check).
        with self.assertRaises(ValueError):
            kp.generate_fnq_population(sa3_codes=("",))

    def test_cascade_allocation_excludes_empty_rows_but_keeps_their_care_hold(self):
        pop = kp.generate_fnq_population(sa3_codes=("A",), households_per_sa3={"A": 1})
        populated, = [r for r in pop["households"] if r["household_count"]]
        empty = next(r for r in pop["households"] if not r["household_count"])
        empty["geography_type"] = "IARE"
        full = kp.build_cascade_twin(pop)
        sparse = kp.build_cascade_twin({**pop, "households": [populated]})
        self.assertEqual(full["agent_count"], 1)
        self.assertEqual(full["resource_events"], sparse["resource_events"])
        self.assertEqual(full["cascade"], sparse["cascade"])
        self.assertEqual(full["care_strata_count"], 1)
        self.assertTrue(full["public_promotion_hold"])
        self.assertTrue(all(row["care_hold"] for row in full["strategy_matrix"]))

    def test_cascade_refuses_inconsistent_household_frames(self):
        pop = kp.generate_fnq_population(sa3_codes=("A",))
        first, *rest = pop["households"]
        for bad in [
            {**pop, "households": [first, first, *rest]},
            {**pop, "total_synthetic_households": 1234},
            {key: value for key, value in pop.items() if key != "total_synthetic_households"},
            {**pop, "synthetic": False}, {**pop, "synthetic": 1},
            {**pop, "sa3_codes": ["B"]}, {**pop, "sa3_codes": ["A", "A"]},
            {**pop, "sa3_codes": ["A", "B"]},
            *({**pop, "households": [{**first, "household_count": n}, *rest]}
              for n in (-1, None, True, "2", 1.5)),
        ]:
            with self.subTest(index=len(bad["households"])), self.assertRaises(ValueError):
                kp.build_cascade_twin(bad)

    def test_cascade_uses_declared_stages_and_household_quantities(self):
        # Force one weighted row through all eight stages. The empty row
        # must have no resource footprint even when every trigger fires.
        pop = kp.generate_fnq_population(sa3_codes=("A",))
        first, second = pop["households"][:2]
        pop["households"] = [{**first, "household_count": 7}, {**second, "household_count": 0}]
        pop["total_synthetic_households"] = 7
        with mock.patch.object(kp, "_deterministic_bool", return_value=True), \
                mock.patch.object(kp, "_deterministic_fraction", return_value=Fraction(1, 2)):
            result = kp.build_cascade_twin(pop)
        self.assertEqual(result["cascade"]["stage_counts"], dict.fromkeys(kp.CASCADE_STAGES, 7))
        self.assertEqual(result["resource_event_count"], 4)
        self.assertEqual([(e["usage_type"], e["quantity"], e["unit"]) for e in result["resource_events"]], [
            ("residential_power_outage", "259", "household_ticks"),
            ("mnhp_battery_depletion", "126", "household_ticks"),
            ("aeromedical_retrieval_delay", "175", "household_ticks"),
            ("emergency_department_presentation", "7", "presentation"),
        ])
        for row in result["resource_events"]:
            self.assertEqual(row["household_count"], 7)
            self.assertEqual(row["household_id"], first["household_id"])

    def test_cascade_stage_accounting_has_consistent_totals(self):
        for n in (1, 50, 500):
            for seed in (0, 932, 20231213):
                bundle = kp.run_twin_pipeline(sa3_codes=("A",), households_per_sa3={"A": n}, seed=seed)
                stages = bundle["cascade"]["stage_counts"]
                self.assertEqual(set(stages), set(kp.CASCADE_STAGES))
                self.assertTrue(all(0 <= count <= n for count in stages.values()))
                events = bundle["resource_events"]
                self.assertEqual(len(events), len({e["usage_id"] for e in events}))
                self.assertTrue(all(int(e["quantity"]) > 0 for e in events))
                for label, stage in (("residential_power_outage", "power_loss"),
                                     ("mnhp_battery_depletion", "mnhp_battery_depletion"),
                                     ("aeromedical_retrieval_delay", "retrieval_delay"),
                                     ("emergency_department_presentation", "ed_surge")):
                    total = sum(e["household_count"] for e in events if e["usage_type"] == label)
                    self.assertEqual(total, stages[stage])
                self.assertLessEqual(stages["ed_surge"], stages["retrieval_delay"])
                self.assertLessEqual(stages["mnhp_battery_depletion"], stages["power_loss"])

    def test_build_cascade_twin_stages_and_guardrails(self) -> None:
        pop = kp.generate_fnq_population(seed=20231213)
        bundle = kp.build_cascade_twin(pop, seed=20231213)
        self.assertEqual(bundle["epistemic_class"], "modelled_scenario")
        self.assertEqual(bundle["kairo_ecs_pinned_revision"], kp.KAIROS_PINNED_REVISION)
        self.assertEqual(bundle["kairo_ecs_version"], kp.KAIROS_VERSION)
        self.assertEqual(bundle["dapane_provider_revision"], kp.DAPANE_PINNED_REVISION)
        self.assertEqual(bundle["voiage_provider_revision"], kp.VOIAGE_PINNED_REVISION)
        self.assertEqual(bundle["seed"], 20231213)
        self.assertEqual(bundle["cascade"]["stages"], list(kp.CASCADE_STAGES))
        self.assertGreater(bundle["resource_event_count"], 0)
        self.assertGreater(bundle["strategy_matrix_count"], 0)
        self.assertEqual(bundle["emails_sent"], 0)
        self.assertIsNone(bundle["causal_effect"])
        self.assertIsNone(bundle["qaly_gain"])
        self.assertIsNone(bundle["icer"])
        self.assertEqual(bundle["track_11_causal_status"], "not_estimable")
        self.assertEqual(bundle["track_11_economic_status"], "not_estimable")

        # All resource events are modelled_scenario with dapane pins.
        for ev in bundle["resource_events"]:
            self.assertEqual(ev["epistemic_class"], "modelled_scenario")
            self.assertIsNone(ev["standalone_mchs_dependency"])
            self.assertEqual(ev["dapane_provider_revision"], kp.DAPANE_PINNED_REVISION)

        # All strategy rows are modelled_scenario with voiage pins.
        for row in bundle["strategy_matrix"]:
            self.assertEqual(row["epistemic_class"], "modelled_scenario")
            self.assertEqual(row["voiage_provider_revision"], kp.VOIAGE_PINNED_REVISION)

        # Reproducibility: same seed -> same replay hash.
        bundle2 = kp.build_cascade_twin(pop, seed=20231213)
        self.assertEqual(
            bundle["deterministic_replay_sha256"],
            bundle2["deterministic_replay_sha256"],
        )

        # The default fixture has no CARE-labelled strata.
        care_bundle = kp.build_cascade_twin(
            pop,
            seed=20231213,
            care_governance_receipt=None,
        )
        self.assertEqual(care_bundle["care_strata_count"], 0)
        self.assertFalse(care_bundle["public_promotion_hold"])
        care_held = kp.build_cascade_twin(
            pop,
            seed=20231213,
            care_governance_receipt={"receipt_id": "care-19-3", "signed_by": "panel"},
        )
        self.assertFalse(care_held["public_promotion_hold"])

    def test_run_twin_pipeline_end_to_end(self) -> None:
        bundle = kp.run_twin_pipeline(seed=20231213)
        self.assertEqual(bundle["slice_id"], kp.SLICE_ID)
        self.assertEqual(bundle["schema_version"], kp.SCHEMA_VERSION)
        self.assertTrue(bundle["offline"])
        self.assertTrue(bundle["synthetic_demonstration"])
        self.assertEqual(
            bundle["data_origin"], "synthetic_abs_datapack_and_deterministic_cascade"
        )
        self.assertIsNotNone(bundle["deterministic_replay_sha256"])
        self.assertEqual(len(bundle["deterministic_replay_sha256"]), 64)

        # Deterministic replay.
        bundle2 = kp.run_twin_pipeline(seed=20231213)
        self.assertEqual(
            bundle["deterministic_replay_sha256"],
            bundle2["deterministic_replay_sha256"],
        )

    def test_build_dapane_usage_ledger_compatible(self) -> None:
        bundle = kp.run_twin_pipeline(seed=20231213)
        ledger = kp.build_dapane_usage_ledger(bundle)
        self.assertEqual(ledger["slice_id"], kp.SLICE_ID)
        self.assertEqual(ledger["epistemic_class"], "modelled_scenario")
        self.assertIsNone(ledger["standalone_mchs_dependency"])
        self.assertEqual(ledger["dapane_provider_revision"], kp.DAPANE_PINNED_REVISION)
        self.assertEqual(ledger["event_count"], bundle["resource_event_count"])
        self.assertEqual(ledger["quotes"], [])
        self.assertEqual(ledger["pricing_status"], "unpriced")
        self.assertIs(ledger["publication_authorised"], False)
        self.assertEqual(ledger["run_id"], bundle["run_id"])
        self.assertEqual([u["quantity"] for u in ledger["usage"]],
                         [ev["quantity"] for ev in bundle["resource_events"]])
        for usage in ledger["usage"]:
            self.assertEqual(usage["epistemic_class"], "modelled_scenario")
            for alloc in ledger["allocations"]:
                for share in alloc["shares"]:
                    self.assertEqual(share["share"], "1.0")

    def test_build_voiage_strategy_table_compatible(self) -> None:
        bundle = kp.run_twin_pipeline(seed=20231213)
        table = kp.build_voiage_strategy_table(bundle)
        self.assertEqual(table["slice_id"], kp.SLICE_ID)
        self.assertEqual(table["epistemic_class"], "modelled_scenario")
        self.assertEqual(table["voiage_provider_revision"], kp.VOIAGE_PINNED_REVISION)
        self.assertEqual(len(table["voh_subgroups"]), 5)
        self.assertEqual(len(set(table["strategy_names"])), len(table["strategy_names"]))
        self.assertEqual(sum(g["population"] for g in table["voh_subgroups"]), 2500)
        self.assertIsNone(table["dcea_baseline_health"])
        self.assertIs(table["publication_authorised"], False)
        self.assertEqual(
            len(table["dcea_strategy_outcomes"]), bundle["strategy_matrix_count"]
        )

    def test_downstream_area_staging_refuses_care_and_changed_snapshots(self):
        for export in (kp.build_dapane_usage_ledger, kp.build_voiage_strategy_table):
            for geo in ("ILOC", "IARE", "SA1", "MESH_BLOCK"):
                pop = kp.generate_fnq_population(sa3_codes=("A",))
                pop["households"][0]["geography_type"] = geo
                for receipt in (None, {"receipt_id": "example", "signed_by": "fixture"}):
                    bundle = kp.finalize_bundle(kp.build_cascade_twin(pop, care_governance_receipt=receipt))
                    with self.subTest(geo=geo, export=export), self.assertRaises(ValueError):
                        export(bundle)
            bundle = kp.run_twin_pipeline()
            bundle["resource_events"][0]["quantity"] = "300000"
            with self.subTest(export=export), self.assertRaises(ValueError):
                export(bundle)
            with self.subTest(rebound=export), self.assertRaises(ValueError):
                export(kp.finalize_bundle(bundle))
            fresh = kp.run_twin_pipeline(care_governance_receipt={"receipt_id": "ok", "signed_by": "fixture"})
            self.assertEqual(export(fresh)["run_id"], fresh["run_id"])
            fresh["strategy_matrix"][0]["affected_households"] = 5000
            with self.subTest(edited=export), self.assertRaises(ValueError):
                export(kp.finalize_bundle(fresh))

    def test_population_is_isolated_from_exports_and_callers(self):
        pop = kp.generate_fnq_population(sa3_codes=("A",))
        original = kp.finalize_bundle(kp.build_cascade_twin(pop))
        table = kp.build_voiage_strategy_table(original)
        pop["households"][0]["geography_type"] = "IARE"
        pop["sa3_codes"].append("B")
        self.assertNotIn("geography_type", original["population"]["households"][0])
        self.assertEqual(original["population"]["sa3_codes"], ["A"])
        self.assertEqual(kp.build_voiage_strategy_table(original), table)
        original["population"]["households"][0]["geography_type"] = "ILOC"
        self.assertNotIn("population", table)
        table["dcea_strata"][0]["population"] = 7
        self.assertEqual(table["voh_subgroups"][0]["population"], 500)

    def test_no_contradictory_population_or_household_metadata(self):
        for seed in (True, None, 42.5):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                kp.generate_fnq_population(seed=seed)
        cases = {"geography_type": "ILOC", "public_promotion_hold": True,
                 "publication_authorised": True, "analytical_admission": True,
                 "country_code": "XX", "care_hold": True, "data_origin": "real",
                 "populate_pinned_revision": "0" * 40, "populate_version": "unknown",
                 "method": "unrecognised", "seed": True}
        for key, value in cases.items():
            pop = kp.generate_fnq_population(sa3_codes=("A",))
            with self.subTest(at="population", key=key), self.assertRaises(ValueError):
                kp.build_cascade_twin({**pop, key: value})
            # Per-row geography is a declared input and handled by the CARE checks.
            if key != "geography_type":
                pop["households"][0][key] = value
                with self.subTest(at="row", key=key), self.assertRaises(ValueError):
                    kp.build_cascade_twin(pop)
        for field in ("geography_type", "public_promotion_hold", "country_code"):
            pop = kp.generate_fnq_population(sa3_codes=("A",))
            pop["households"][0]["dimensions"][field] = "IARE"
            with self.subTest(at="dimensions", field=field), self.assertRaises(ValueError):
                kp.build_cascade_twin(pop)

    def test_duplicated_ipf_geography_cannot_override_scope(self):
        seed = [{"geography_type": "ILOC", "sa3_code": "A"}]
        fitted = kp.ipf_synthesize(seed, [self.margin("geography_type", ILOC=1)],
                                   ["geography_type"], 1)
        pop = {"sa3_codes": ["A"], "epistemic_class": "modelled_scenario",
               "synthetic": True, "total_synthetic_households": 1, "households": fitted}
        self.assertTrue(kp.build_cascade_twin(pop)["public_promotion_hold"])
        del fitted[0]["geography_type"]
        with self.assertRaises(ValueError):
            kp.build_cascade_twin(pop)
        fitted[0]["geography_type"] = "SA3"
        with self.assertRaises(ValueError):
            kp.build_cascade_twin(pop)

    def test_twin_identity_includes_household_and_governance_state(self):
        first = kp.run_twin_pipeline(sa3_codes=("A",))
        small = kp.run_twin_pipeline(sa3_codes=("A",), households_per_sa3={"A": 1})
        self.assertNotEqual(first["run_id"], small["run_id"])
        self.assertEqual({e["run_id"] for e in first["resource_events"]}, {first["run_id"]})
        before = first["deterministic_replay_sha256"]
        self.assertEqual(kp.finalize_bundle(first)["deterministic_replay_sha256"], before)
        first["population"]["households"][0]["geography_type"] = "IARE"
        self.assertNotEqual(kp.finalize_bundle(first)["deterministic_replay_sha256"], before)

    def test_offline_cli_zero_network_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            out_a = base / "a.json"
            out_b = base / "b.json"

            with mock.patch.object(
                socket,
                "create_connection",
                side_effect=AssertionError("network forbidden"),
            ):
                rc_a = kp.main(
                    ["--offline", "--output", str(out_a), "--seed", "20231213"]
                )
                rc_b = kp.main(
                    ["--offline", "--output", str(out_b), "--seed", "20231213"]
                )
            self.assertEqual(rc_a, 0)
            self.assertEqual(rc_b, 0)
            self.assertEqual(out_a.read_bytes(), out_b.read_bytes())

            # Parent directory symlink refused.
            real_dir = base / "real_dir"
            real_dir.mkdir()
            sym_dir = base / "sym_dir"
            sym_dir.symlink_to(real_dir)
            self.assertEqual(
                kp.main(["--offline", "--output", str(sym_dir / "esc.json")]), 2
            )
            self.assertFalse((real_dir / "esc.json").exists())

    def test_deterministic_helpers_range(self) -> None:
        for i in range(50):
            b = kp._deterministic_bool(f"key-{i}", threshold=0.5)
            self.assertIsInstance(b, bool)
        for i in range(50):
            f = kp._deterministic_fraction(f"key-{i}")
            self.assertGreaterEqual(f, 0)
            self.assertLess(f, 1)


if __name__ == "__main__":
    unittest.main()
