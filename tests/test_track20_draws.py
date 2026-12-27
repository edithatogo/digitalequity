# SPDX-License-Identifier: Apache-2.0
"""Synthetic two-stratum comparisons on the locked provider grid."""
from fractions import Fraction as F
import math
from pathlib import Path
import sys
import unittest

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import verify_track20_draws as draws


class TestDraws(unittest.TestCase):
    def test_synthesis_and_transfer_choices_are_explicit(self):
        rows, constraints, args, n = draws.ensemble_request(False)
        self.assertEqual(n, 34)
        self.assertEqual(rows, [{"group": "a"}, {"group": "b"}])
        self.assertEqual([t["keys"] for t in constraints[0]["targets"]], [["a"], ["b"]])
        self.assertEqual([t["low"] for t in constraints[0]["targets"]], [10, 20])
        self.assertEqual([t["high"] for t in constraints[0]["targets"]], [90, 80])
        self.assertEqual((args["seed"], args["total_population_target"]), (42, None))
        self.assertIs(args["protected_strata_present"], False)
        self.assertEqual(draws.ensemble_request(True), (rows, constraints,
                         {**args, "protected_strata_present": True}, n))
        with self.assertRaises(ValueError):
            draws.ensemble_request(1)
        for altered in ([], [dict(draw_id=0)], "changed", None):
            with self.assertRaises(ValueError):
                draws.unpack(altered, False)
            with self.assertRaises(ValueError):
                draws.exchange(altered)

    def test_larger_group_decides_the_sign_without_reordering(self):
        sample = [(10., 20.), (90., 80.)] + [(30., 70.), (20., 60.), (70., 30.), (75., 25.)] * 8
        rows = [dict(draw_id=i, a=a, b=b) for i, (a, b) in enumerate(sample)]
        decision, ids = draws.gate(rows)
        self.assertEqual(ids, list(range(2, 34)))
        self.assertEqual(decision["parameter_samples"], {"priority": [0, 0, 1, 1]*8})
        self.assertEqual(decision["nb_matrix"], [[0, -400], [0, -500], [0, 400], [0, 500]] * 8)
        for altered in (rows[:-1], rows[::-1], rows[:2] + rows[2:3]*32):
            with self.assertRaises(ValueError):
                draws.gate(altered)
        for change in (dict(a=10.), dict(a=90.), dict(b=20.), dict(b=80.),
                       dict(a=60., b=60.), dict(draw_id=True),
                       dict(a=float("nan")), dict(a=24), dict(a=60.001, b=60.)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                draws.gate(rows[:3] + [rows[3] | change] + rows[4:])

    def test_refuse_missing_or_held_samples_before_use(self):
        from unittest.mock import Mock
        for raw in ("[]", "null", '{"draw_id":0,"draw_id":1}', '[{"public_promotion_hold":true}]'):
            with self.subTest(raw=raw):
                engine = Mock()
                engine.synthesize_credal_ensemble_json.return_value = raw
                evaluator, experiment = Mock(), Mock()
                with self.assertRaises(ValueError):
                    draws.replay(engine, evaluator, experiment, Path("."))
                rows, limits, config, count = draws.ensemble_request(True)
                engine.synthesize_credal_ensemble_json.assert_called_once_with(
                    draws.encode(rows), draws.encode(limits), draws.encode(config), count)
                evaluator.assert_not_called()
                experiment.assert_not_called()

    def test_closed_inputs_require_correct_fields_and_training_support(self):
        rows = [dict(draw_id=i, a=a, b=b) for i, (a, b) in enumerate(
            [(10., 20.), (90., 80.)] + [(40., 60.), (60., 40.)] * 16)]
        with self.assertRaisesRegex(ValueError, "fold"):
            draws.gate(rows)
        rows[1]["a"] = 89.
        with self.assertRaisesRegex(ValueError, "envelope"):
            draws.gate(rows)
        rows[0]["area"] = "unexpected"
        with self.assertRaisesRegex(ValueError, "columns"):
            draws.gate(rows)

    def test_refuse_malformed_provider_numbers(self):
        for x in (True, "1", float("nan"), float("inf"), None, 1.01):
            with self.subTest(x=x), self.assertRaises(ValueError):
                draws.check_number(x, 1)
        draws.check_number(1.0 + 1e-13, 1)

    def test_ensemble_uses_typed_envelopes_and_validates_list_shape(self):
        from unittest.mock import Mock
        from interop import households

        values = [{"draw_id": n} for n in range(34)]
        name = "synthesize_credal_ensemble_json"
        trace, engine = [], Mock()
        args = draws.ensemble_request(False)
        self.assertIs(type(args[0]), list)
        provider = getattr(engine, name)
        provider.return_value = draws.encode(values)
        self.assertEqual(households.call(draws.cohort.PINS, trace, engine, name, *args), values)
        provider.assert_called_once_with(*map(draws.encode, args[:3]), 34)
        self.assertEqual(trace, [[name, draws.stamp(dict(arguments=list(args))),
                                  draws.stamp(dict(result=values))]])
        for bad in (values[:-1], values + [{}], values[:-1] + [{}], values[:-1] + [1], values[0]):
            provider.return_value = draws.encode(bad)
            with self.assertRaises(ValueError):
                households.call(draws.cohort.PINS, trace, engine, name, *args)
        for bad in ("[{}]", '[{"x":0,"x":1}]', '[{"x":NaN}]'):
            provider.return_value = bad
            with self.assertRaises(ValueError):
                households.call(draws.cohort.PINS, trace, engine, name, *args)
        provider.reset_mock()
        for count in (True, 34., 0, 35, -1):
            with self.assertRaises(ValueError):
                households.call(draws.cohort.PINS, trace, engine, name, *args[:3], count)
        provider.assert_not_called()
        self.assertEqual(len(trace), 1)

    def test_registered_information_study_excludes_both_boundaries(self):
        import json
        from frontier import sequential_exchange as wire

        scores = [178, -32, 518, 54, 112, -190, -28, 128, -52, 184, 308, 426, -208, 424,
                  368, 348, 22, -292, -124, 110, -406, 134, -416, 482, 52, 292, 70, -460,
                  -182, -626, -42, 290]
        case = dict(prior=[1]*32, payoffs=[[0, n] for n in scores],
                    signals=[[[1, 3] if n > 0 else [3, 1] for n in scores],
                             [[0, 1] if n > 0 else [1, 0] for n in scores]])
        header, body = wire.request([case]).split(b"\n", 1)
        meta = json.loads(header)
        self.assertEqual(meta["rows"], 32)
        self.assertIs(meta["public_promotion_hold"], True)
        self.assertEqual(meta["request_sha256"], "da0ea384417dd502d702e8021180dcc1e63d094209cb70c6b19c02ebe2470d43")
        self.assertEqual(wire.digest(body), meta["request_sha256"])
        with self.assertRaises(ValueError):
            wire.envelope(body, 8)
        with self.assertRaises(ValueError):
            wire.envelope(b"", 6, wire.digest(body))
        with self.assertRaises(ValueError):
            wire.request([case, case])
        case["payoffs"][0][1] += 1
        with self.assertRaises(ValueError):
            wire.request([case])

    def test_welfare_changes_subtract_the_mean_and_preserve_group_order(self):
        from copy import deepcopy

        for a, b in ((1., 4.), (4., 1.)):
            row = dict(draw_id=5, a=a, b=b)

            def mean(x, y):
                atkinson = (x**a * y**b) ** .2
                kolm = -10 * math.log((a * math.exp(-x/10) + b * math.exp(-y/10))/5)
                average = (a*x + b*y)/5
                return dict(mean_health=average, atkinson_edeh=atkinson, kolm_edeh=kolm,
                            atkinson_inequality_index=1-atkinson/average, kolm_inequality_index=average-kolm)

            ctl, active = mean(5, 10), mean(6, 9)
            change = active["mean_health"] - ctl["mean_health"]
            result = dict(group_labels=["a", "b"], group_weights=[a/5, b/5], analysis_type="dcea_atkinson_kolm",
                          baseline=ctl, intervention=active, delta_mean_health=change,
                          atkinson_epsilon=1., kolm_alpha=.1)
            for metric in ("atkinson", "kolm"):
                name = metric + "_edeh"
                delta = active[name] - ctl[name]
                result["delta_" + name] = delta
                result["delta_" + metric + "_equity"] = delta - change
                result["equity_efficiency_quadrant_" + metric] = "win_win" if a > b else "equity_tradeoff"
            checked = draws.welfare(row, lambda method, payload: result)
            self.assertEqual((checked[0], checked[-1]), (5, draws.stamp(result)))
            for field in ("delta_mean_health", "delta_atkinson_edeh", "delta_kolm_edeh",
                          "delta_atkinson_equity", "delta_kolm_equity"):
                adjacent = math.nextafter(result[field], math.inf)
                with self.subTest(field=field, first=a), self.assertRaises(ValueError):
                    draws.welfare(row, lambda method, payload: result | {field: adjacent})
            for path in (("delta_atkinson_equity",), ("equity_efficiency_quadrant_kolm",),
                         ("group_weights",), ("group_labels",), ("intervention", "mean_health"),
                         ("baseline", "atkinson_inequality_index"), ("baseline", "kolm_edeh")):
                bad = deepcopy(result)
                container = bad[path[0]] if len(path) == 2 else bad
                leaf = container[path[-1]]
                container[path[-1]] = leaf[::-1] if isinstance(leaf, (str, list)) else leaf + 1e-4
                with self.subTest(path=path), self.assertRaises(ValueError):
                    draws.welfare(row, lambda method, payload: bad)


if __name__ == "__main__":
    unittest.main()
