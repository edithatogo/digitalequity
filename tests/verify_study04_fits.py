# SPDX-License-Identifier: Apache-2.0
"""Check the complete Study 04 candidate grid with independent least squares."""
from collections import defaultdict
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import random
import sys

if sys.version_info[:3] != (3, 15, 1):
    raise SystemExit("use the pinned consumer")

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import grouped_hinges as grouped


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def panel(trial):
    rng = random.Random(41004 + trial)
    data = []
    for area in range(48 + 2 * (trial % 12)):
        context = Fraction(rng.randint(0, 31), 32)
        base = rng.randint(4, 96)
        for year in range(3):
            x = base + Fraction(rng.randint(-8, 8), 2)
            if trial % 4 == 0:
                x = 10 * (x // 10)
            y = 700 - 2*x + 3*year + 10*context + 4*max(0, x-38) - 3*max(0, x-72)
            y += Fraction(rng.randint(-200, 200), 8)
            data.append(grouped.Row(area, area % 5, year, x, context, y))
    rng.shuffle(data)
    return data


def design(rows, knots):
    x = rows[:, 3]
    return np.column_stack((np.ones(len(x)), x, rows[:, 4], rows[:, 2],
                            *(np.maximum(x - knot, 0.) for knot in knots)))


def predictions(rows, test, spec):
    # Data are spaced at half-unit intervals. The type 7 deciles are
    # multiples of 0.05, so the final rounding here removes only roundoff.
    x = rows[:, 3]
    q = np.quantile(x, np.arange(1, 10)/10, method="linear").round(8)
    knots = [q[k-1] for k in spec]
    if len(set(knots)) != len(knots):
        return None
    for knot in knots:
        if min(len(set(rows[mask, 0])) for mask in (x < knot, x > knot)) < 10:
            return None
    matrix = design(rows, knots)
    fit, _, rank, _ = np.linalg.lstsq(matrix, rows[:, 5], rcond=None)
    if rank != matrix.shape[1]:
        return None
    rss = np.sum((matrix @ fit - rows[:, 5])**2)
    return knots, fit, rss, design(test, knots) @ fit


def verify():
    specs = [s for n in (0, 1, 2) for s in combinations(range(1, 10), n)]
    attempts = refused = comparisons = 0
    for trial in range(24):
        rows = panel(trial)
        actual = grouped.select(rows)
        require(set(actual["folds"]) == set(range(5)), "group inventory")
        require(set(actual["loss"]) == set(specs), "loss inventory")
        data = np.asarray(rows, dtype=float)
        losses = {s: [] for s in specs}
        for held in [None, *range(5)]:
            validation = np.zeros(len(rows), dtype=bool) if held is None else data[:, 1] == held
            train = data[~validation]
            left, right = min(train[:, 3]), max(train[:, 3])
            in_range = (data[:, 3] >= left) & (data[:, 3] <= right)
            valid = data[validation & in_range]
            if held is None:
                models = actual["full"]
            else:
                fold = actual["folds"][held]
                models = fold["fits"]
                require(fold["span"] == (left, right), "training span")
                for flag, subset in (("scored", valid), ("excluded", data[validation & ~in_range])):
                    require(fold[flag] == tuple((i, y) for i, _, y, *_ in subset), "support keys")
            require(set(models) == set(specs), "model inventory")
            for s in specs:
                attempts += 1
                oracle = predictions(train, valid, s)
                model = models[s]
                require((oracle is None) == (model is None), "feasibility")
                if oracle is None:
                    refused += 1
                    losses[s] = None
                    continue
                knots, fit, rss, predicted = oracle
                np.testing.assert_allclose(np.asarray(model.knots, float), knots, rtol=0, atol=1e-12)
                np.testing.assert_allclose(np.asarray(model.coef, float), fit, rtol=1e-9, atol=1e-8)
                np.testing.assert_allclose(float(model.rss), rss, rtol=1e-10, atol=1e-8)
                if held is None:
                    continue
                by_area = defaultdict(list)
                for area, error in zip(valid[:, 0], abs(predicted-valid[:, 5]), strict=True):
                    by_area[area].append(error)
                require(set(by_area) == set(fold["losses"][s]), "loss support")
                for area, errors in by_area.items():
                    mean = float(np.mean(errors))
                    require(abs(float(fold["losses"][s][area]) - mean) < 1e-8, "area error")
                    if losses[s] is not None:
                        losses[s].append(mean)
        averages = {}
        for spec, areas in losses.items():
            score = actual["loss"][spec]
            require((score is None) == (areas is None), "pooled feasibility")
            if areas is not None:
                comparisons += 1
                averages[spec] = np.mean(areas)
                require(abs(float(score) - averages[spec]) < 1e-8, "pooled score")
        best = min(averages.values())
        tied = [spec for spec, loss in averages.items() if abs(loss-best) < 1e-9]
        require(actual["winner"] == min(tied, key=lambda k: (len(k), k)), "decile selection")
    require((attempts, refused, comparisons) == (6624, 3164, 494), "incomplete synthetic panel")
    return dict(synthetic=True, panels=24, candidates=attempts, refused=refused,
                available_scores=comparisons, empirical_admission=False)


if __name__ == "__main__":
    print(json.dumps(verify(), allow_nan=False, sort_keys=True))
