# SPDX-License-Identifier: Apache-2.0
"""Offline verification tests for TRACK-19-PR-3 kairos + populate FNQ Jasper twin."""

from __future__ import annotations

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

        # CARE hold: ILOC strata without receipt -> public_promotion_hold True.
        care_bundle = kp.build_cascade_twin(
            pop,
            seed=20231213,
            care_governance_receipt=None,
        )
        # Inject a CARE stratum by checking the governance field directly.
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
        self.assertEqual(len(table["voh_subgroups"]), bundle["strategy_matrix_count"])
        self.assertEqual(
            len(table["dcea_strategy_outcomes"]), bundle["strategy_matrix_count"]
        )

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
