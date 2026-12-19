# SPDX-License-Identifier: Apache-2.0
"""Separate fictional joint resource accounting from real evidence checks.

No fitting, utility conversion, effect inference or cost-effectiveness ratios.
"""

import re
from fractions import Fraction

SCOPE = {
    "epistemic_status": "fictional_arithmetic_only",
    "perspective": "fictional_operator",
    "currency": "tokens",
    "price_year": 2090,
    "horizon_years": 2,
    "timing": "start_of_year",
    "output_unit": "fictional_service_units",
}
UNITS = {"equipment": "module", "field_work": "labour_hour"}
ARMS = ("intervention", "comparator")


def fixture():
    """Two fictional joint states. Quantities include explicit zeroes in each arm."""

    def state(name, weight, prices, quantities, output):
        usage = []
        for period, pairs in enumerate(quantities):
            for resource, pair in zip(UNITS, pairs, strict=True):
                usage.append(
                    {
                        "period": period,
                        "resource": resource,
                        "unit": UNITS[resource],
                        **dict(zip(ARMS, pair, strict=True)),
                    }
                )
        return {
            "id": name,
            "weight": weight,
            "prices": {
                resource: {
                    "amount": amount,
                    "per": UNITS[resource],
                    "currency": "tokens",
                    "price_year": 2090,
                    "basis": "fictional_marginal",
                }
                for resource, amount in zip(UNITS, prices, strict=True)
            },
            "usage": usage,
            "output": dict(zip(ARMS, output, strict=True)),
        }

    return {
        **SCOPE,
        "real_rate": "0.10",
        "states": [
            state(
                "one",
                "0.25",
                ("10", "11"),
                [(("2", "1"), ("1", "1")), (("0", "0"), ("2", "1"))],
                ("8", "4"),
            ),
            state(
                "two",
                "0.75",
                ("20", "22"),
                [(("1", "1"), ("0", "1")), (("0", "0"), ("1", "2"))],
                ("2", "4"),
            ),
        ],
    }


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def shape(value, keys):
    require(isinstance(value, dict) and value.keys() == set(keys), "missing or unexpected fields")


def quantity(value):
    """Bounded non-negative decimal literal. Unknown and suppressed never mean zero."""
    require(
        isinstance(value, str) and re.fullmatch(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,8})?", value),
        "expected explicit non-negative decimal string",
    )
    return Fraction(value)


def discounted_costs(state, rate):
    shape(state["prices"], UNITS)
    prices = {}
    for resource, unit in UNITS.items():
        price = state["prices"][resource]
        shape(price, ("amount", "per", "currency", "price_year", "basis"))
        require(
            price["basis"] == "fictional_marginal"
            and price["currency"] == SCOPE["currency"]
            and type(price["price_year"]) is int
            and price["price_year"] == SCOPE["price_year"]
            and price["per"] == unit,
            "ineligible price or missing conversion",
        )
        prices[resource] = quantity(price["amount"])
    outstanding = {(t, r) for t in range(SCOPE["horizon_years"]) for r in UNITS}
    require(
        isinstance(state["usage"], list) and len(state["usage"]) == len(outstanding),
        "incomplete resource history",
    )
    costs = {arm: {r: Fraction(0) for r in UNITS} for arm in ARMS}
    for row in state["usage"]:
        shape(row, ("period", "resource", "unit", *ARMS))
        t, r = row["period"], row["resource"]
        require(
            type(t) is int and isinstance(r, str) and (t, r) in outstanding and row["unit"] == UNITS[r],
            "invalid or repeated resource period or incompatible unit",
        )
        outstanding.remove((t, r))
        for arm in ARMS:
            costs[arm][r] += prices[r] * quantity(row[arm]) / (1 + rate) ** t
    return costs


def evaluate(example):
    """Exact finite-distribution moments from paired states, never products of marginal means."""
    shape(example, (*SCOPE, "states", "real_rate"))
    require(
        all(type(example[k]) is type(v) and example[k] == v for k, v in SCOPE.items()),
        "unsupported scope or evidence status",
    )
    rate = quantity(example["real_rate"])
    states = example["states"]
    require(isinstance(states, list) and len(states) == 2, "requires both fictional states")
    rows = []
    means = {r: Fraction(0) for r in UNITS}
    joint = []
    for state, name in zip(states, ("one", "two"), strict=True):
        shape(state, ("id", "weight", "prices", "usage", "output"))
        weight = quantity(state["weight"])
        require(state["id"] == name and weight > 0, "missing state or invalid probability")
        costs = discounted_costs(state, rate)
        for resource in UNITS:
            means[resource] += weight * (costs["intervention"][resource] - costs["comparator"][resource])
        intervention, comparator = (sum(costs[arm].values()) for arm in ARMS)
        shape(state["output"], ARMS)
        change = quantity(state["output"]["intervention"]) - quantity(state["output"]["comparator"])
        delta = intervention - comparator
        joint.append((weight, delta, change))
        rows.append(
            {
                "id": name,
                "weight": str(weight),
                "intervention": str(intervention),
                "comparator": str(comparator),
                "delta_cost": str(delta),
                "delta_output": str(change),
            }
        )
    require(sum(w for w, _, _ in joint) == 1, "probabilities must sum to one")
    x = sum(w * c for w, c, _ in joint)
    y = sum(w * d for w, _, d in joint)
    return {
        **SCOPE,
        "real_rate": example["real_rate"],
        "output_basis": "undiscounted_horizon_total",
        "states": rows,
        "mean_delta_by_resource": {r: str(m) for r, m in means.items()},
        "mean_delta_cost": str(x),
        "mean_delta_output": str(y),
        "variance_delta_cost": str(sum(w * (c - x) ** 2 for w, c, _ in joint)),
        "variance_delta_output": str(sum(w * (d - y) ** 2 for w, _, d in joint)),
        "cost_output_covariance": str(sum(w * (c - x) * (d - y) for w, c, d in joint)),
    }
