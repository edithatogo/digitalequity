# SPDX-License-Identifier: Apache-2.0
"""An exact one-year decision on a fixed, invented support. No empirical inputs."""

from fractions import Fraction
from itertools import product
from statistics import mean

PRICES = (180000, 300000, 500000, 620000)
VALUES = (1000, 17500, 35000, 70000, 350000)
CASES = tuple(product(VALUES, (0, 50)))
AXES = ("uptake", "effect", "cost")
HOURS, HOURLY_RATE = 100, 200
MAINTENANCE = HOURS * HOURLY_RATE


def _folds():
    # Within each price and uptake pair, outer and inner levels have
    # equal sums. Interleave parity classes for Voiage's two-fold split.
    groups = [[], []]
    for u, e, c in product((2, 4, 8, 10), (1, 3), PRICES):
        fold = (u in (2, 10)) ^ (e == 1) ^ (c in (PRICES[0], PRICES[-1]))
        groups[int(fold)].append((u, e, c))
    return tuple(s for pair in zip(*groups, strict=True) for s in pair)


STATES = _folds()


def costs(price):
    """Time-zero capital plus within-year incremental hours, constant 2026 AUD."""
    if type(price) is not int or price not in PRICES:
        raise ValueError("expected a synthetic capital price")
    return {"resource_cost": price + MAINTENANCE, "commonwealth": price // 2,
            "state": price // 4, "operator": price // 4 + MAINTENANCE}


def increments(value, recovery):
    """Value of additional health points less full resources plus terminal value."""
    if type(value) is not int or type(recovery) is not int or (value, recovery) not in CASES:
        raise ValueError("expected a complete registered valuation and recovery pair")
    return tuple(u * e * value - costs(price)["resource_cost"] + price * recovery // 100
                 for u, e, price in STATES)


def evaluate(value, recovery):
    """Compare exact finite expectations with the current trajectory at zero."""
    gains = increments(value, recovery)
    expected = mean(gains)
    build = expected > 0
    best = max(0, expected)
    perfect = mean(max(0, delta) for delta in gains) - best
    regret = mean(max(0, delta) - (delta if build else 0) for delta in gains)
    if perfect != regret:
        raise ValueError("forgone value disagrees with EVPI")
    partial = {}
    for index, name in enumerate(AXES):
        groups = {}
        for state, gain in zip(STATES, gains, strict=True):
            groups.setdefault(state[index], []).append(gain)
        # One decision per observed level. At ties choose the trajectory.
        improved = sum(max(0, sum(group)) for group in groups.values())
        amount = Fraction(improved, len(gains)) - best
        if not 0 <= amount <= perfect:
            raise ValueError("partial value outside information bounds")
        partial[name] = float(amount)
    before_capital = mean(u * e * value - MAINTENANCE for u, e, _ in STATES)
    threshold = Fraction(100 * before_capital, 100 - recovery)
    return {"value_per_point": value, "recovery_percent": recovery,
            "action": "build" if build else "trajectory", "net_benefit": expected,
            "break_even_price": float(threshold), "mean_regret": regret, "evpi": perfect,
            "evppi": partial, "evsi": None, "net_benefit_of_sampling": None,
            "empirical_estimate": False, "publication_authorised": False}
