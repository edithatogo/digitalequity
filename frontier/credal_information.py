# SPDX-License-Identifier: Apache-2.0
"""Two held Australian payoff scenarios. No joint law or health effects are inferred."""
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
import math

from frontier import paignia_credal_cofunding as pg
from frontier import percolation_robust_voi as voi
from frontier import voiage_decision_analytics as metrics

SCALE = 64
GRID = 32
# Exact outer enclosures on the Track 19 grid. The tests reconstruct these
# from explicit limits, separate from the provider used for integration.
ENCLOSURES = {
    "commonwealth_state_cost_shifting":
        "cebafc8e1b537362348b3bc340ac3483e7247bb1d7a8288498ce05223c803be3",
    "mbsp_uomo_coinvestment_disclosure":
        "d5ffd16e8ef5f8e066c224bb3c3f43edfbc529e043c87627a8365b4e7e1a2ca6",
}


def _encode(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def design(name, enclosure):
    """Form a conservative product of outer bounds, without fitting a joint law."""
    identity = sha256(_encode(enclosure)).hexdigest()
    pg.require(name in ENCLOSURES and ENCLOSURES[name] == identity, "changed Paignia enclosure")
    axes = [[Fraction(enclosure["payoffs"][side][bound]) for bound in ("lower_exact", "upper_exact")]
            for side in ("row", "column")]
    scores = []
    for row, column in product(*axes):
        score = (row + column) * SCALE
        pg.require(row > 0 and column > 0 and score.denominator == 1, "invalid utility scale")
        scores.append([8 * SCALE, int(score)])
    study = dict(prior=[1] * 4, payoffs=scores, costs=[8, 16], rate_bps=500, signals=[
        [[3, 1], [3, 1], [1, 3], [1, 3]], [[1, 0], [0, 1], [1, 0], [0, 1]],
    ])
    return dict(game=name, domain="hypothetical_utility_only", units_per_point=SCALE,
                joint_attainability_claimed=False, prior_from_data=False,
                actions=["fallback", "agreement"], corners=[[float(x), float(y)] for x, y in product(*axes)],
                enclosure_sha256=identity, synthetic=True, country="AU", slice_id=voi.SLICE_ID,
                epistemic_class=voi.EPISTEMIC_CLASS, public_promotion_hold=True,
                track_11_causal_status=voi.TRACK_11_STATUS, track_11_economic_status=voi.TRACK_11_STATUS,
                empirical_admission=False, economic_model_accepted=False, empirical_design_accepted=False,
                publication_authorised=False, care_approval=False, emails_sent=0,
                causal_effect=None, qaly_gain=None, icer=None,
                study=study, reference=voi.sequential_evsi(**study),
                regret=voi.minimax_regret_decision({
                    "fallback": {"outer_box": (8 * SCALE, 8 * SCALE)},
                    "agreement": {"outer_box": (scores[0][1], scores[-1][1])},
                }))


def compare_information(case, rows, enclosure):
    """The provider solves gross information, without timing or study charges."""
    pg.require(type(case) is dict and type(case.get("game")) is str, "missing game identity")
    expected_case = design(case["game"], enclosure)
    pg.require(_encode(case) == _encode(expected_case), "changed study, decision or holds")
    base = Fraction(expected_case["reference"]["current_value"])
    expected = [dict(current=str(base), expected=str(base + Fraction(entry["evsi"])),
                     evsi=entry["evsi"], branches=branches)
                for entry, branches in zip(case["reference"]["fixed"], (0, 2, 6), strict=True)]
    pg.require(_encode(rows) == _encode(expected), "wrong gross values or incomplete branch count")


def check_welfare(pair, report):
    """Use the paired welfare functions only on dimensionless fictional scores."""
    pg.require(type(pair) in (tuple, list) and len(pair) == 2 and
               all(type(n) in (int, float) and 0 < n <= 8 for n in pair), "unsupported utility pair")
    pg.require(type(report) is dict, "missing welfare report")
    for field in ("atkinson_epsilon", "kolm_alpha"):
        metrics._finite_number(report.get(field), field)
    required = {"mean_health", "atkinson_edeh", "kolm_edeh",
                "atkinson_inequality_index", "kolm_inequality_index"}
    for arm in ("baseline", "intervention"):
        pg.require(type(report.get(arm)) is dict and set(report[arm]) == required, "incomplete welfare arm")
    a, k = metrics._voiage_dcea_metrics(
        [report], baseline=[4, 4], intervention=pair, labels=["row", "column"],
        weights=[0.5, 0.5], epsilons=[1.0], alphas=[0.5])
    x, y = pair
    results = {}
    for label, row, expected in (("atkinson", a[0], math.sqrt(x * y)),
                                 ("kolm", k[0], -2 * math.log((math.exp(-x/2) + math.exp(-y/2)) / 2))):
        pg.require(abs(row["strategy_edeh"] - expected) < 1e-12 and abs(row["baseline_edeh"] - 4) < 1e-12,
                   "welfare formula mismatch")
        mean = (x + y) / 2
        index = 1 - expected / mean if label == "atkinson" else mean - expected
        for arm, avg, loss in (("baseline", 4., 0.), ("intervention", mean, index)):
            for field, target in (("mean_health", avg), (label + "_inequality_index", loss)):
                value = metrics._finite_number(report[arm][field], field)
                pg.require(abs(value - target) < 1e-12, "wrong mean or inequality index")
        # Voiage labels the improving dimension in a trade-off.
        # An effectively zero change in either dimension is neutral.
        efficiency, equity = mean - 4, expected - mean
        quadrant = "neutral"
        if abs(efficiency) > 1e-12 and abs(equity) > 1e-12:
            quadrant = {
                (True, True): "win_win",
                (False, True): "equity_tradeoff",
                (True, False): "efficiency_tradeoff",
                (False, False): "lose_lose",
            }[efficiency > 0, equity > 0]
        pg.require(row["upstream_quadrant"] == quadrant, "wrong welfare quadrant")
        results[label] = row["strategy_edeh"]
    return results
