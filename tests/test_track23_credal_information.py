# SPDX-License-Identifier: Apache-2.0
"""Gross and net information in two invented games. No provider or data access."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import credal_information as link
from frontier import paignia_credal_cofunding as games


def boxes():
    def limits(left, right):
        def label(x):
            return f"{x.numerator}/{x.denominator}"
        return dict(lower=float(left), upper=float(right), lower_exact=label(left), upper_exact=label(right))

    def make(n, row, column, gain):
        return dict(method="paignia/credal-nash-2x2-outer-enclosure", grid_divisions=32,
                    total_cells=1024, retained_cells=n, vertex_count=4,
                    first_action_shares=dict(row=limits(0, 1), column=limits(0, 1)),
                    payoffs=dict(row=limits(*row), column=limits(*column)),
                    max_deviation_gain=round(float(gain), 6), max_deviation_gain_exact=str(gain))

    return {
        "commonwealth_state_cost_shifting": make(1024, (1, 8), (F(3, 2), 8), F(5, 2)),
        "mbsp_uomo_coinvestment_disclosure": make(42, (F(47, 16), 8), (F(185, 64), 7), F(305, 256)),
    }


def payoffs():
    return ((160, 576, 608, 1024), (373, 636, 697, 960))


class TestInformation(unittest.TestCase):
    def test_fixed_box_identity_and_no_joint_or_health_claim(self):
        self.assertEqual(set(boxes()), set(games.default_australian_games()))
        for (name, box), values in zip(boxes().items(), payoffs(), strict=True):
            original = deepcopy(box)
            case = link.design(name, box)
            self.assertEqual(box, original)
            self.assertEqual(case["domain"], "hypothetical_utility_only")
            self.assertEqual(case["epistemic_class"], "modelled_scenario")
            self.assertIs(case["synthetic"], True)
            self.assertIs(case["public_promotion_hold"], True)
            for key in ("joint_attainability_claimed", "prior_from_data", "empirical_admission",
                        "care_approval", "publication_authorised", "economic_model_accepted"):
                self.assertIs(case[key], False)
            for key in ("track_11_causal_status", "track_11_economic_status"):
                self.assertEqual(case[key], "not_estimable")
            self.assertEqual(case["study"]["payoffs"], [[512, i] for i in values])
            self.assertEqual(case["study"]["prior"], [1]*4)
            self.assertEqual(case["study"]["costs"], [8, 16])
            self.assertEqual(case["study"]["rate_bps"], 500)
            self.assertEqual(case["regret"]["recommended_strategy"], "agreement")
            self.assertEqual(case["regret"]["max_regret_by_strategy"],
                             dict(fallback=max(values)-512, agreement=512-min(values)))

    def test_all_sequential_policies_by_state_replication(self):
        for (name, box), values in zip(boxes().items(), payoffs(), strict=True):
            case = link.design(name, box)
            actual = case["reference"]
            # Four repetitions per state. In precisely one repetition
            # the first observation misclassifies the row. No recursion.
            states = [(int((i >= 2) != (j == 3)), i % 2, score)
                      for i, score in enumerate(values) for j in range(4)]

            def best(rows):
                return F(max(512*len(rows), sum(row[2] for row in rows)), 16)

            initial = best(states)
            self.assertEqual(actual["current_value"], str(initial))
            self.assertEqual(F(actual["evpi"]), sum(best([row]) for row in states) - initial)
            policies = [(F(), F(), F())]
            for buy in product((False, True), repeat=2):
                value, cost = F(), F(8)
                for i in (0, 1):
                    group = [row for row in states if row[0] == i]
                    if buy[i]:
                        cost += F(16*len(group)*20, 16*21)
                        value += sum(best([row for row in group if row[1] == j]) for j in (0, 1))
                    else:
                        value += best(group)
                gain = value-initial
                policies.append((gain * F(400, 441) - cost, gain, cost))

            def triple(r):
                return tuple(F(r[key]) for key in ("net_pv", "evsi", "cost_pv"))

            self.assertEqual(list(map(triple, actual["fixed"])), [policies[i] for i in (0, 1, 4)])
            self.assertEqual(triple(actual["adaptive"]), max(policies))
            tree = actual["adaptive"]["tree"]
            if name.startswith("commonwealth"):
                self.assertEqual(tree["choice"], "sample")
                self.assertEqual([child["choice"] for child in tree["children"]], ["sample", "stop"])
            else:
                self.assertEqual(tree["choice"], "stop")

    def test_reject_every_changed_leaf_wrong_game_and_partial_box(self):
        def changed(tree):
            for key, value in tree.items():
                if isinstance(value, dict):
                    for nested in changed(value):
                        yield dict(tree, **{key: nested})
                else:
                    yield dict(tree, **{key: value + 1 if type(value) in (int, float) else value + "0"})
                yield {k: v for k, v in tree.items() if k != key}

        for name, box in boxes().items():
            for obj in changed(box):
                with self.assertRaises(ValueError):
                    link.design(name, obj)
            for replacement in ("other", next(other for other in boxes() if name != other)):
                with self.assertRaises(ValueError):
                    link.design(replacement, box)
            with self.assertRaises(ValueError):
                link.design(name, dict(box, analytical_admission=True))

    def test_changed_gross_values_or_branch_counts_are_refused(self):
        for (name, box), (value, info) in zip(boxes().items(), (
                ("592", ("0", "16", "64")), ("1333/2", ("0", "0", "29/2"))), strict=True):
            case = link.design(name, box)
            rows = [dict(current=value, expected=str(F(value)+F(g)), evsi=g, branches=n)
                    for g, n in zip(info, (0, 2, 6), strict=True)]
            link.compare_information(case, rows, box)
            for key, new in (("country", "other"), ("game", "other"), ("public_promotion_hold", False),
                             ("care_approval", True), ("empirical_admission", True), ("enclosure_sha256", "wrong"),
                             ("study", dict(case["study"], rate_bps=0)), ("reference", {})):
                with self.subTest(field=key), self.assertRaises(ValueError):
                    link.compare_information(case | {key: new}, rows, box)
            changed = deepcopy(case)
            changed["reference"]["fixed"][2]["evsi"] = "9"
            forged = deepcopy(rows)
            forged[2].update(evsi="9", expected=str(F(value)+9))
            with self.assertRaises(ValueError):
                link.compare_information(changed, forged, box)
            with self.assertRaises(ValueError):
                link.compare_information(case, rows, dict(box, retained_cells=0))
            for i, row in enumerate(rows):
                for key in row:
                    bad = deepcopy(rows)
                    bad[i][key] = -1 if key == "branches" else str(F(row[key])+1)
                    with self.assertRaises(ValueError):
                        link.compare_information(case, bad, box)
            for fewer in (rows[1:], rows[::-1], rows*2):
                with self.assertRaises(ValueError):
                    link.compare_information(case, fewer, box)

    def test_welfare_tolerance_is_absolute_on_each_axis(self):
        for near in (0., 1e-12, -1e-12):
            for clear in (1., -1.):
                self.assertEqual(link._quadrant(near, clear), "neutral")
                self.assertEqual(link._quadrant(clear, near), "neutral")
        beyond = math.nextafter(1e-12, math.inf)
        for mean, equity, label in ((beyond, beyond, "win_win"), (-beyond, beyond, "equity_tradeoff"),
                                    (beyond, -beyond, "efficiency_tradeoff"), (-beyond, -beyond, "lose_lose")):
            self.assertEqual(link._quadrant(mean, equity), label)

    def test_all_welfare_values_and_mismatched_context(self):
        for name, box in boxes().items():
            case = link.design(name, box)
            for x, y in case["corners"]:
                m, d = (x+y)/2, (x-y)/2
                expected = {"atkinson": math.exp((math.log(x)+math.log(y))/2),
                            "kolm": m - 2*math.log(math.cosh(d/2))}
                report = dict(analysis_type="dcea_atkinson_kolm", group_labels=["row", "column"],
                              group_weights=[.5, .5], atkinson_epsilon=1., kolm_alpha=.5,
                              delta_mean_health=m-4, baseline=dict(mean_health=4.), intervention=dict(mean_health=m))
                for family, value in expected.items():
                    report["baseline"][family+"_edeh"] = 4.
                    report["intervention"][family+"_edeh"] = value
                    report["baseline"][family+"_inequality_index"] = 0.
                    report["intervention"][family+"_inequality_index"] = (
                        1 - value / m if family == "atkinson" else m - value)
                    report["delta_"+family+"_edeh"] = value-4
                    report["delta_"+family+"_equity"] = (value-4) - (m-4)
                    report["equity_efficiency_quadrant_"+family] = (
                        "lose_lose" if m < 4 else "efficiency_tradeoff" if x != y else "neutral")
                self.assertEqual(link.check_welfare([x, y], report), expected)
                for family in expected:
                    label = "equity_efficiency_quadrant_" + family
                    for other in ("win_win", "lose_lose", "efficiency_tradeoff", "equity_tradeoff", "neutral"):
                        if report[label] != other:
                            with self.subTest(family=family, label=other), self.assertRaises(ValueError):
                                link.check_welfare([x, y], report | {label: other})
                for arm in ("baseline", "intervention"):
                    for field in report[arm]:
                        for v in (True, report[arm][field]+0.001, None):
                            invalid = deepcopy(report)
                            invalid[arm][field] = v
                            with self.subTest(arm=arm, changed=field), self.assertRaises(ValueError):
                                link.check_welfare([x, y], invalid)
                if x == y == 8:
                    for family in expected:
                        delta = "delta_" + family + "_edeh"
                        equity = "delta_" + family + "_equity"
                        label = "equity_efficiency_quadrant_" + family
                        # Individually plausible rounded changes can imply the
                        # opposite side of the threshold on subtraction.
                        for shift in (-8e-13, 8e-13):
                            crossed = report | {"delta_mean_health": 4+shift, delta: 4-shift, equity: -shift}
                            self.assertGreater(abs(crossed[delta] - crossed["delta_mean_health"]), 1e-12)
                            with self.subTest(family=family, shift=shift), self.assertRaises(ValueError):
                                link.check_welfare([x, y], crossed)
                        for field in ("delta_mean_health", delta, equity):
                            adjusted = math.nextafter(report[field], math.inf)
                            with self.subTest(field=field), self.assertRaises(ValueError):
                                link.check_welfare([x, y], report | {field: adjusted})
                        for signed in (3.999999999998, 4.000000000002):
                            for classification in ("neutral", "efficiency_tradeoff", "win_win"):
                                crossed = report | {delta: signed, equity: signed-4, label: classification}
                                with self.subTest(change=signed, kind=family), self.assertRaises(ValueError):
                                    link.check_welfare([x, y], crossed)
                        # Individually tiny changes to the reported arm values
                        # can also put their difference outside the tie region.
                        altered = deepcopy(report)
                        altered["baseline"][family+"_edeh"] += 8e-13
                        altered["intervention"][family+"_edeh"] -= 8e-13
                        with self.assertRaises(ValueError):
                            link.check_welfare([x, y], altered)
                bad = deepcopy(report)
                bad["intervention"]["kolm_edeh"] += 0.01
                bad["delta_kolm_edeh"] += 0.01
                bad["delta_kolm_equity"] += 0.01
                for changed in (dict(report, group_weights=[.8, .2]), dict(report, delta_mean_health=m),
                                dict(report, atkinson_epsilon=True), dict(report, kolm_alpha="0.5"),
                                dict(report, group_labels=["column", "row"]), bad):
                    with self.assertRaises(ValueError):
                        link.check_welfare([x, y], changed)


if __name__ == "__main__":
    unittest.main()
