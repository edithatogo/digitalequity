# SPDX-License-Identifier: Apache-2.0
"""Offline verification tests for TRACK-19-PR-2 paignia + UOGTO co-funding games."""

from __future__ import annotations

import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from frontier import paignia_credal_cofunding as pg


class Track19PaigniaCofundingTests(unittest.TestCase):
    def test_credal_nash_exact_oracles_and_refusals(self) -> None:
        # Matching Pennies unique Nash is (0.5, 0.5) with payoff (0, 0).
        mp = pg.enclose_credal_nash_2x2(
            [
                {
                    "row_payoffs": [[1, -1], [-1, 1]],
                    "column_payoffs": [[-1, 1], [1, -1]],
                }
            ],
            grid_divisions=16,
        )
        self.assertLessEqual(mp["first_action_shares"]["row"]["lower"], 0.5)
        self.assertGreaterEqual(mp["first_action_shares"]["row"]["upper"], 0.5)
        self.assertLessEqual(mp["first_action_shares"]["column"]["lower"], 0.5)
        self.assertGreaterEqual(mp["first_action_shares"]["column"]["upper"], 0.5)
        self.assertLess(mp["retained_cells"], mp["total_cells"])

        # Prisoner's Dilemma: Defect strictly dominates -> unique equilibrium (0, 0).
        pd = pg.enclose_credal_nash_2x2(
            [
                {
                    "row_payoffs": [[3, 0], [5, 1]],
                    "column_payoffs": [[3, 5], [0, 1]],
                }
            ],
            grid_divisions=16,
        )
        self.assertEqual(pd["first_action_shares"]["row"]["lower"], 0.0)
        self.assertEqual(pd["first_action_shares"]["column"]["lower"], 0.0)
        self.assertLessEqual(pd["first_action_shares"]["row"]["upper"], 1.0 / 16 + 1e-6)
        self.assertLessEqual(
            pd["first_action_shares"]["column"]["upper"], 1.0 / 16 + 1e-6
        )

        # Invalid inputs refused.
        with self.assertRaisesRegex(ValueError, "at least one vertex"):
            pg.enclose_credal_nash_2x2([])
        with self.assertRaisesRegex(ValueError, "grid_divisions"):
            pg.enclose_credal_nash_2x2(
                [{"row_payoffs": [[1, 0], [0, 1]], "column_payoffs": [[1, 0], [0, 1]]}],
                grid_divisions=pg.MAX_GRID_DIVISIONS + 1,
            )

    def test_correlated_equilibrium_chicken_social_welfare_and_ic(self) -> None:
        # Classic Chicken: CE maximizes social welfare at 5.25 > mixed Nash 4.6667.
        res = pg.solve_correlated_equilibrium_2x2(
            row_payoffs=[[6, 2], [7, 0]],
            col_payoffs=[[6, 7], [2, 0]],
            objective="social_welfare",
        )
        self.assertEqual(res["method"], pg.CLARABEL_METHOD)
        self.assertEqual(res["status"], "ApproximateOptimum")
        self.assertTrue(res["primal_diagnostics"]["within_tolerance"])
        self.assertAlmostEqual(res["objective_value"], 10.5, places=6)
        self.assertAlmostEqual(res["joint_distribution"]["00"], 0.5, places=6)
        self.assertAlmostEqual(res["joint_distribution"]["01"], 0.25, places=6)
        self.assertAlmostEqual(res["joint_distribution"]["10"], 0.25, places=6)
        self.assertAlmostEqual(res["joint_distribution"]["11"], 0.0, places=6)
        for inc in res["primal_diagnostics"]["incentives"]:
            self.assertLessEqual(inc["weighted_gain"], 1e-12)

    def test_pipeline_deterministic_replay_uogto_and_guardrails(self) -> None:
        r1 = pg.run_cofunding_pipeline(grid_divisions=16)
        r2 = pg.run_cofunding_pipeline(grid_divisions=16)
        self.assertEqual(
            r1["deterministic_replay_sha256"], r2["deterministic_replay_sha256"]
        )
        self.assertEqual(r1["country_code"], "AU")
        self.assertEqual(r1["epistemic_class"], "modelled_scenario")
        self.assertTrue(r1["synthetic_demonstration"])
        self.assertEqual(r1["emails_sent"], 0)
        self.assertIsNone(r1["standalone_mchs_dependency"])
        self.assertFalse(r1["platinum_storage_tier_in_rust"])
        self.assertEqual(r1["track_11_causal_status"], "not_estimable")
        self.assertIsNone(r1["causal_effect"])
        self.assertIsNone(r1["qaly_gain"])
        self.assertIsNone(r1["icer"])

        self.assertEqual(
            sorted(r1["games"].keys()),
            [
                "commonwealth_state_cost_shifting",
                "mbsp_uomo_coinvestment_disclosure",
            ],
        )
        for game in r1["games"].values():
            self.assertFalse(game["point_arpu_opex_claimed"])
            self.assertEqual(
                game["correlated_equilibrium"]["status"], "ApproximateOptimum"
            )
            self.assertEqual(game["uogto_annotation"]["@type"], "uogto:NormalFormGame")
            self.assertEqual(
                game["uogto_annotation"]["uogto:pinnedRevision"],
                pg.UOGTO_PINNED_REVISION,
            )

        with self.assertRaisesRegex(ValueError, "Australia"):
            pg.run_cofunding_pipeline(country_code="NZ")
        with self.assertRaisesRegex(ValueError, "causal_estimate is refused"):
            pg.run_cofunding_pipeline(epistemic_class="causal_estimate")

        care_held = pg.run_cofunding_pipeline(
            grid_divisions=8, strata=[{"sa3_code": "3150101", "geography_type": "ILOC"}]
        )
        self.assertTrue(care_held["governance"]["public_promotion_hold"])
        care_ok = pg.run_cofunding_pipeline(
            grid_divisions=8,
            strata=[{"sa3_code": "3150101", "geography_type": "ILOC"}],
            care_governance_receipt={"receipt_id": "care-19-2", "signed_by": "panel"},
        )
        self.assertFalse(care_ok["governance"]["public_promotion_hold"])

    def test_offline_cli_zero_network_symlink_and_interop_refusal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            out_a = base / "a.json"
            out_b = base / "b.json"
            req_a = base / "reqs.json"

            with mock.patch.object(
                socket,
                "create_connection",
                side_effect=AssertionError("network forbidden"),
            ):
                rc_a = pg.main(
                    [
                        "--offline",
                        "--output",
                        str(out_a),
                        "--paignia-requests",
                        str(req_a),
                        "--grid-divisions",
                        "16",
                    ]
                )
                rc_b = pg.main(
                    ["--offline", "--output", str(out_b), "--grid-divisions", "16"]
                )
            self.assertEqual(rc_a, 0)
            self.assertEqual(rc_b, 0)
            self.assertEqual(out_a.read_bytes(), out_b.read_bytes())

            # Collision refused.
            self.assertEqual(
                pg.main(
                    [
                        "--offline",
                        "--output",
                        str(out_a),
                        "--paignia-requests",
                        str(out_a),
                    ]
                ),
                2,
            )

            # Parent directory symlink refused.
            real_dir = base / "real_dir"
            real_dir.mkdir()
            sym_dir = base / "sym_dir"
            sym_dir.symlink_to(real_dir)
            self.assertEqual(
                pg.main(["--offline", "--output", str(sym_dir / "esc.json")]), 2
            )
            self.assertFalse((real_dir / "esc.json").exists())

        proc = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                str(ROOT / "tests" / "verify_track19_paignia_uogto_interop.py"),
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("uogto", proc.stderr)

        # An empty/unrelated dummy uogto module MUST NOT produce status: passed.
        with tempfile.TemporaryDirectory() as fake_tmp:
            fake_dir = Path(fake_tmp).resolve()
            (fake_dir / "uogto.py").write_text("", encoding="utf-8")
            env = {
                "PATH": "",
                "PYTHONPATH": str(fake_dir),
            }
            fake_proc = subprocess.run(
                [
                    sys.executable,
                    "-S",
                    str(ROOT / "tests" / "verify_track19_paignia_uogto_interop.py"),
                ],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            self.assertNotEqual(fake_proc.returncode, 0)
            self.assertNotIn('"status": "passed"', fake_proc.stdout)


if __name__ == "__main__":
    unittest.main()
