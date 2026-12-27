# SPDX-License-Identifier: Apache-2.0
"""Offline verification tests for TRACK-19-PR-2 paignia + UOGTO co-funding games."""

from __future__ import annotations

import json
import os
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
from frontier import paignia_provider as provider


class TypedGameExchange(unittest.TestCase):
    def test_signed_payoffs_keep_binary64_bits_and_exclude_nonfinite_values(self):
        import math
        import struct
        from frontier import paignia_exchange as exchange

        game = {"row_payoffs": [[-0.0, -1.75], [1.0 / 3.0, math.nextafter(0.0, 1.0)]],
                "column_payoffs": [[-1.0, 0.0], [3.0, 2.0]]}
        data = {"operation": "optimize", "objective": "column_payoff", "game": game}
        restored = exchange.unpack("optimize", exchange.packet("optimize", data))
        self.assertEqual(data, restored)
        native = exchange.native_request("optimize", restored)
        for side, matrix in native["game"].items():
            for i, row in enumerate(matrix):
                for j, bits in enumerate(row):
                    self.assertEqual(bits.to_bytes(8, "big"), struct.pack(">d", game[side][i][j]))
        for value in (math.inf, -math.inf, math.nan):
            game["column_payoffs"][0][1] = value
            with self.assertRaises(ValueError):
                exchange.packet("optimize", data)

    def test_exact_hull_and_ontology_round_trip_separately(self):
        from frontier import paignia_exchange as exchange
        from frontier import provider_ipc as ipc

        cases = (("enclose", {"operation": "enclose", "grid": 1, "vertices": [[-1, 2**62 + 3]]},
                  {"shares": [[[0, 1], [1, 1]]], "retained": 1}),
                 ("annotate", {"title": "Synthetic Δ", "players": []},
                  {"@type": "uogto:NormalFormGame", "@id": "urn:example:synthetic"}))
        for method, payload, answer in cases:
            raw = exchange.packet(method, payload)
            self.assertEqual(exchange.unpack(method, raw), payload)
            reply = exchange.packet(method, answer, ipc.digest(payload))
            self.assertEqual(exchange.unpack(method, reply, ipc.digest(payload)), answer)
            for invalid in (b"{}", raw, reply + bytes(1), reply[:-1]):
                with self.assertRaises(ValueError):
                    exchange.unpack(method, invalid, ipc.digest(payload))
            with self.assertRaises(ValueError):
                exchange.unpack(method, reply, "0" * 64)

    def test_unapproved_header_or_operation_stops_before_rust(self):
        import json
        from frontier import paignia_exchange as exchange
        from frontier import provider_ipc as ipc

        data = {"operation": "enclose", "grid": 8, "vertices": []}
        raw = exchange.packet("enclose", data)
        line, body = raw.split(b"\n", 1)
        header = json.loads(line)
        with mock.patch.object(exchange, "execute", side_effect=AssertionError("native reached")):
            for key, value in (("public_promotion_hold", False), ("medallion_layer", "silver"),
                               ("epistemic_class", "observed"), ("rows", float(header["rows"])),
                               ("method", "optimize"), ("uogto_revision", "0" * 40),
                               ("provider_revision", "0" * 40), ("payload_sha256", "0" * 64),
                               ("unexpected", 1), ("direction", "reply"), ("schema_version", "next")):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    altered = ipc.encode({**header, key: value}) + b"\n" + body
                    exchange.dispatch(ROOT, "enclose", altered, ipc.digest(data))
            changed = {**data, "grid": 16}
            with self.assertRaises(ValueError):
                exchange.dispatch(ROOT, "enclose", exchange.packet("enclose", changed), ipc.digest(data))
            with self.assertRaises(ValueError):
                exchange.dispatch(ROOT, "optimize", exchange.packet("optimize", data), ipc.digest(data))
            with self.assertRaises(ValueError):
                exchange.packet("other", data)

    def test_transport_preserves_integer_pairs_signed_words_and_text(self):
        """Stress only the transport. None of these arbitrary cells are used to fit a model."""
        import json
        import math
        import random
        import struct
        import pyarrow as pa
        from frontier import paignia_exchange as wire
        from frontier import provider_ipc as ipc

        rng = random.Random(226)

        def number():
            while True:
                x, = struct.unpack(">d", rng.randbytes(8))
                if math.isfinite(x):
                    return x

        def ratio():
            return [rng.randrange(-(2**63), 2**63), rng.randrange(1, 2**63)]

        frames = words = refusals = 0
        for n in range(256):
            sides = ("row_payoffs", "column_payoffs")
            matrix = {s: [[number(), number()] for _ in range(2)] for s in sides}
            corner = {s: [[ratio(), ratio()] for _ in range(2)] for s in sides}
            # Empty and nonempty labels, extra lines, and non-ASCII text.
            cases = {
                "annotate": dict(title=f"case {n}\n Δ", actions=["", "action"],
                                 uogto_revision=pg.UOGTO_PINNED_REVISION, epistemic_class="modelled_scenario"),
                "enclose": dict(operation="enclose", grid=1+n%128, vertices=[corner]),
                "optimize": dict(operation="optimize", objective="row_payoff", game=matrix),
            }
            for method, data in cases.items():
                identity = ipc.digest({"example": n}) if n % 2 else None
                msg = wire.packet(method, data, identity)
                line, body = msg.split(b"\n", 1)
                header = json.loads(line)
                with pa.ipc.open_stream(body) as reader:
                    table = reader.read_all()
                    table.validate(full=True)
                    self.assertEqual(table.num_rows, header["rows"])
                value = wire.unpack(method, msg, identity)
                self.assertEqual(ipc.encode(data), ipc.encode(value))
                frames += 1
                native = wire.native_request(method, value)
                if method == "optimize":
                    values = [x for x in table["real"].to_pylist() if x is not None]
                    expected = [x for s in sorted(sides) for row in matrix[s] for x in row]
                    self.assertEqual(struct.pack(">8d", *values), struct.pack(">8d", *expected))
                    for s in sides:
                        for old, new in zip(matrix[s], native["game"][s], strict=True):
                            self.assertEqual(struct.pack(">dd", *old), struct.pack(">QQ", *new))
                            words += 2
                else:
                    self.assertEqual(native, data)
                for key, wrong in (("direction", "unknown"), ("public_promotion_hold", 1),
                                   ("provider_revision", "e"*40), ("medallion_layer", "platinum"),
                                   ("rows", table.num_rows+1), ("format", "json"), ("uogto_revision", "e"*40)):
                    with self.assertRaises(ValueError):
                        wire.unpack(method, ipc.encode({**header, key: wrong}) + b"\n" + body, identity)
                    refusals += 1
                with self.assertRaises(ValueError):
                    wire.unpack(method, msg, None if identity else ipc.digest({"example": n}))
                refusals += 1
        self.assertEqual((frames, words, refusals), (768, 2048, 6144))


class Track19PaigniaCofundingTests(unittest.TestCase):
    def test_migrated_solver_and_exporter_require_configured_providers(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            for operation in (
                lambda: pg.run_cofunding_pipeline(grid_divisions=1),
                lambda: pg.enclose_credal_nash_2x2(
                    [dict(row_payoffs=[[1, 2], [3, 4]], column_payoffs=[[1, 2], [3, 4]])], grid_divisions=2),
                lambda: pg.solve_correlated_equilibrium_2x2([[1, 2], [3, 4]], [[1, 2], [3, 4]]),
                lambda: pg.build_uogto_game_annotation(
                    game_id="game", title="cooperation", row_player="first", col_player="second",
                    row_actions=("a", "b"), col_actions=("c", "d"))):
                with self.subTest(operation=operation), self.assertRaisesRegex(ValueError, "pinned provider"):
                    operation()
        self.assertFalse(hasattr(pg, "_solve_linear_4x4"))
        self.assertFalse(hasattr(pg, "_extrema_at"))

    def test_check_additional_objectives_against_a_unique_dominant_outcome(self):
        for key, expected in (("row_payoff", 8), ("column_payoff", 11), ("social_welfare", 19)):
            result = pg.solve_correlated_equilibrium_2x2(
                [[8, 6], [1, 0]], [[11, 2], [7, 0]], objective=key,
                probability_tolerance=0., incentive_tolerance=(0., 0.))
            self.assertEqual(result["objective"], key)
            self.assertAlmostEqual(result["objective_value"], expected, places=7)
            self.assertEqual(result["joint_distribution_exact"], ["1/1", "0/1", "0/1", "0/1"])
            self.assertIsNone(result["native"]["joint_distribution_exact"])
            self.assertTrue(result["certificate"]["within_tolerance"])
            self.assertTrue(result["certificate"]["independently_checked"])
            self.assertEqual(len(result["primal_diagnostics"]["incentives"]), 4)

    def test_rational_witness_checks_the_original_game_and_keeps_the_native_answer(self):
        from fractions import Fraction

        row, col = pg._parse_bimatrix2([[6, 2], [7, 0]], [[6, 7], [2, 0]], "chicken")
        game = {"row_payoffs": row, "column_payoffs": col}
        native = {
            "method": pg.CLARABEL_METHOD, "contract_version": pg.CLARABEL_VERSION,
            "backend_version": pg.CLARABEL_BACKEND_VERSION, "objective": "social_welfare",
            "status": "ApproximateOptimum", "joint_distribution_exact": None,
            "joint_distribution": {"00": 0.5, "01": 0.25, "10": 0.25, "11": 0.},
            "objective_value": 10.5, "certificate": {"incentives": [.75, 0., .75, 0.]},
        }
        result = provider.exact_witness(native, game)
        self.assertEqual(result["joint_distribution_exact"], ["1/2", "1/4", "1/4", "0/1"])
        self.assertEqual(result["certificate"]["mass_multiplier_exact"], "21/2")
        self.assertEqual(result["certificate"]["incentives_exact"], ["3/4", "0/1", "3/4", "0/1"])
        self.assertEqual(result["native"], native)
        self.assertIsNone(native["joint_distribution_exact"])
        # A tiny payoff change preserves the binary64 values but breaks this exact proof.
        altered = ((row[0][0], row[0][1]), (row[1][0] + Fraction(1, 2**60), row[1][1]))
        self.assertEqual(float(altered[1][0]), float(row[1][0]))
        with self.assertRaisesRegex(ValueError, "rational witness"):
            provider.exact_witness(native, dict(game, row_payoffs=altered))
        for change in (dict(certificate={"incentives": [0.]*4}), dict(objective_value=11.),
                       dict(joint_distribution={k: .5 for k in native["joint_distribution"]}),
                       # Feasible pure Nash with a lower objective. No matching dual upper bound.
                       dict(joint_distribution={"00": 0., "01": 1., "10": 0., "11": 0.},
                            objective_value=9.)):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "rational witness"):
                provider.exact_witness({**native, **change}, game)

    def test_mixed_only_game_cannot_drop_the_equalizing_shares(self):
        from fractions import Fraction

        # Row indifferent at q = 1/3, column indifferent at p = 2/3.
        game = {"row_payoffs": [[2, 0], [0, 1]], "column_payoffs": [[0, 1], [2, 0]]}
        self.assertEqual(provider._mixed_witnesses([game]), {(Fraction(2, 3), Fraction(1, 3))})
        bounds = [[[0, 1], [2, 1]], [[0, 1], [2, 1]]]
        shares = [[[0, 1], [1, 1]], [[0, 1], [1, 1]]]
        data = dict(grid=3, total=9, retained=9, shares=shares, payoffs=bounds, gain=[2, 1])
        provider._enclosure(data, {"hull_vertices": [game]}, 3)
        for change in (dict(shares=[[[0, 1], [1, 3]], shares[1]]),
                       dict(shares=[shares[0], [[2, 3], [1, 1]]]),
                       dict(payoffs=[[[1, 1], [2, 1]], bounds[1]])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                provider._enclosure({**data, **change}, {"hull_vertices": [game]}, 3)

    def test_standalone_annotation_uses_current_exporter_and_requires_distinct_actions(self):
        case = pg.default_australian_games()["commonwealth_state_cost_shifting"]
        fields = ("game_id", "title", "row_player", "row_actions", "col_player", "col_actions")
        inputs = {key: case[key] for key in fields}
        doc = pg.build_uogto_game_annotation(**inputs)
        self.assertEqual(doc["@id"], "urn:digitalequity:track19:commonwealth_state_cost_shifting")
        self.assertEqual(doc["paignia:pinnedRevision"], pg.UOGTO_PINNED_REVISION)
        self.assertEqual(doc["@context"]["uogto"], "https://w3id.org/uogto/core#")
        for player, side in zip(doc["uogto:hasPlayer"], ("row", "col"), strict=True):
            actions = [entry["paignia:label"] for entry in player["paignia:actions"]]
            self.assertEqual(actions, list(inputs[side+"_actions"]))
        with self.assertRaisesRegex(ValueError, "repeated"):
            pg.build_uogto_game_annotation(**dict(inputs, row_actions=("one", "one")))
        with self.assertRaisesRegex(ValueError, "two actions"):
            pg.build_uogto_game_annotation(**dict(inputs, col_actions=("one",)))

    def test_missing_or_mixed_roots_and_bad_limits_are_refused_before_cargo(self):
        with mock.patch.object(provider, "workspace", side_effect=AssertionError("unexpected build")):
            with mock.patch.dict(os.environ, {"DHE_PAIGNIA_ROOT": "relative", "DHE_UOGTO_ROOT": "/other"}):
                with self.assertRaisesRegex(ValueError, "absolute"):
                    pg.run_cofunding_pipeline()
                with self.assertRaisesRegex(ValueError, "both pinned"):
                    pg.run_cofunding_pipeline(uogto_root=ROOT)
            matrix = [[1, 2], [3, 4]]
            for invalid in ("1/0", "1/9223372036854775808", True, 2**63, -(2**63)-1):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    pg.enclose_credal_nash_2x2([
                        {"row_payoffs": [[1, invalid], [3, 4]], "column_payoffs": matrix}])
            for change in (dict(objective="arpu"), dict(probability_tolerance=True),
                           dict(probability_tolerance=-1), dict(incentive_tolerance=[0., -1.]),
                           dict(incentive_tolerance=[0.]), dict(incentive_tolerance=[0., float("nan")])):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    pg.solve_correlated_equilibrium_2x2(matrix, matrix, **change)

    def test_control_must_be_historical_even_when_both_providers_are_installed(self):
        from importlib.util import module_from_spec, spec_from_file_location

        spec = spec_from_file_location("historical", ROOT / "tests/verify_track19_paignia_uogto_interop.py")
        historical = module_from_spec(spec)
        spec.loader.exec_module(historical)
        for grid in (1, 7, 16, 32):
            raw = historical.reference_bytes(grid)
            self.assertEqual(json.loads(raw)["grid_divisions"], grid)
        with self.assertRaisesRegex(RuntimeError, "controls"):
            historical.reference_bytes(True)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"DHE_PAIGNIA_REFERENCES": tmp}):
                with self.assertRaisesRegex(RuntimeError, "missing"):
                    historical.reference_bytes(1)
                (Path(tmp) / "1.json").write_bytes(raw)
                with self.assertRaisesRegex(RuntimeError, "digest"):
                    historical.reference_bytes(1)

    def test_native_credal_bounds_and_uncertified_decisions_refused(self):
        cfg = pg.default_australian_games()["commonwealth_state_cost_shifting"]
        box = [[[0, 1], [1, 1]], [[0, 1], [1, 1]]]
        values = [[[1, 1], [8, 1]], [[3, 2], [8, 1]]]
        data = dict(grid=1, total=1, retained=1, shares=box, payoffs=values, gain=[5, 2])
        self.assertEqual(provider._enclosure(data, cfg, 1)["retained_cells"], 1)
        for change in (dict(grid=True), dict(total=2), dict(retained=0), dict(gain=[True, 1]),
                       dict(gain=[1, 0]), dict(gain=[-1, 5]), dict(payoffs=[]), dict(payoffs=box),
                       dict(gain=[0, 1]), dict(payoffs=[[[2, 1], [8, 1]], values[1]]),
                       dict(shares=[[[0, 1], [1, 2]], box[1]])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                provider._enclosure({**data, **change}, cfg, 1)
        cert = dict(weights=[1, 0, 0, 0], objective=[13.25, 13.25], gains=[0, 0],
                    gap=0, mass_error=0, stationarity=0, negative=0, dual_nonnegative=True,
                    mass_multiplier=13.25, nonnegativity=[0, 5.375, 4.625, 8.5], incentives=[0]*4)
        game = cfg["representative_ce_game"]
        self.assertEqual(provider._equilibrium(cert, game)["objective_value"], 13.25)
        for key in cert:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                provider._equilibrium({k: v for k, v in cert.items() if k != key}, game)
        for change in (dict(gap=1e-7), dict(gains=[1, 0]), dict(dual_nonnegative=1),
                       dict(extra=True), dict(nonnegativity=[0, 5.375, 4.625, True]),
                       dict(nonnegativity=[0, 5.375, 4.625, 8.500000000000002]),
                       dict(mass_multiplier=13.250000000000002, stationarity=1e-9),
                       dict(mass_multiplier=True), dict(mass_multiplier=float("inf")),
                       dict(incentives=[0, 0, 0, -1e-15], stationarity=1e-9),
                       dict(incentives=[0, 0, 0]), dict(incentives=[0, 0, 0, 1]),
                       dict(incentives=[1, 0, 0, 0]), dict(incentives=[0, 1, 0, 0]),
                       dict(incentives=[0, 0, 1, 0]),
                       dict(weights=[True, 0, 0, 0]), dict(weights=[0.9, 0, 0, 0]),
                       dict(weights=[0, 0, 0, 1], objective=[4.75, 4.75]),
                       dict(objective=[13.2500000000005]*2),
                       dict(weights=[1, 0, 0, 1e-15], objective=[13.25, 13.25000000000001]),
                       dict(weights=[1-1e-15, 1e-15, 0, 0], mass_error=1e-15,
                            objective=[13.24999999999998, 13.25]),
                       dict(weights=[0, 0, 1, 0], objective=[8.625, 8.625]),
                       dict(objective=[13.26, 13.26]), dict(stationarity=float("nan")),
                       dict(weights=[1.1, 0, 0, -0.1])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                provider._equilibrium({**cert, **change}, game)

    def test_native_requires_both_pinned_roots_and_valid_grid(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with mock.patch.object(pg, "enclose_credal_nash_2x2", side_effect=AssertionError("fallback")):
                for opts in ({"paignia_root": root}, {"uogto_root": root},
                             {"paignia_root": root, "uogto_root": root}):
                    with self.subTest(opts=opts), self.assertRaises(ValueError):
                        pg.run_cofunding_pipeline(**opts)
                for grid in (0, True, 129):
                    with self.assertRaisesRegex(ValueError, "grid_divisions"):
                        pg.run_cofunding_pipeline(grid_divisions=grid, paignia_root=root, uogto_root=root)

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
            self.assertEqual(game["uogto_annotation"]["@context"]["uogto"], "https://w3id.org/uogto/core#")
            self.assertFalse(r1["provider_execution"]["ontology_entailment_claimed"])
            self.assertFalse(r1["provider_execution"]["normal_form_class_declared_in_core"])
            self.assertIsNone(game["correlated_equilibrium"]["joint_distribution_exact"])
            self.assertEqual(
                game["uogto_annotation"]["paignia:pinnedRevision"],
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
