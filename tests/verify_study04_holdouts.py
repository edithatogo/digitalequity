# SPDX-License-Identifier: Apache-2.0
"""Independent regression and score comparison for the Study 04 outer tests."""
from fractions import Fraction as F
import json
from pathlib import Path
import random
import sys

if sys.version_info[:3] != (3, 15, 1):
    raise SystemExit("use the pinned consumer")

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier import outer_holdouts as outer


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sample(rng, trial):
    areas, cells, expected = [], [], []
    groups = 5 + trial % 3
    for i in range(47 + 3*trial):
        low, total = rng.randint(0, 20), rng.randint(21, 49)
        context, g = F(low, total), i % groups
        areas.append(outer.Area(i, g, low, total, i % 3, 0))
        base = rng.randrange(5, 94)
        for t in range(4):
            x = F(2*base + rng.randint(-5, 5), 2)
            if t == 3 and (i % 19 == 3 or trial == 5 and g == 0):
                x = 100
            y = (700 + 5*context + 2*t - x + F(31, 10)*max(0, x-37)
                 - F(8, 3)*max(0, x-68) + F(rng.randint(-50, 50), 10))
            cells.append(outer.Cell(i, 2020+t, None if t == 0 and i % 29 == 0 else x,
                                    None if t == 1 and i % 31 == 0 else y))
            if i % 29 and i % 31:
                expected.append((i, g, t, x, context, y))
    rng.shuffle(cells)
    rng.shuffle(areas)
    years = [2011, 2012, 2013, 2014, 2015, 2020, 2021, 2022, 2023]
    frame = outer.freeze(years, areas, cells)
    require(list(frame.rows) == expected, "eligibility or ordering")
    result = outer.compare(years, areas, cells, locked=frame)
    return groups, np.array(expected, float), result, len(frame.exclusions)


def independent_fits(table, training, groups):
    calibrated, anchors = {}, {}
    require(set(training) == set(range(groups)), "outer jurisdiction inventory")
    for g in range(groups):
        train = table[(table[:, 1] != g) & (table[:, 2] < 3)]
        test = table[table[:, 1] == g]
        require(tuple(map(tuple, train[:, [0, 2]])) == training[g]["keys"], "training support")
        x = train[:, 3]
        deciles = np.quantile(x, np.arange(1, 10)/10).round(7)
        np.testing.assert_allclose(deciles[[0, 8]], np.array(training[g]["central"], float),
                                   rtol=0, atol=1e-10)

        def project(spec):
            knots = [deciles[i-1] for i in spec]

            def matrix(v):
                return np.column_stack([np.ones(len(v)), v[:, 3], v[:, 4], v[:, 2]] +
                                       [np.maximum(v[:, 3]-cut, 0) for cut in knots])

            beta, _, rank, _ = np.linalg.lstsq(matrix(train), train[:, 5], rcond=None)
            require(rank == len(beta), "singular independent fit")
            return matrix(test) @ beta, [(k, np.sign(b)) for k, b in zip(knots, beta[4:], strict=True)
                                         if abs(b) > 1e-8]

        linear, _ = project(())
        selected, anchors[g] = project(training[g]["winner"])
        for row, p, q in zip(test, linear, selected, strict=True):
            i, _, t, access, _, y = row
            calibrated[int(i), int(t)] = (g, access, y, p, q, x.min() <= access <= x.max(),
                                           deciles[0] <= access <= deciles[-1])
    require(len(calibrated) == len(table), "incomplete prediction support")
    return calibrated, anchors


def independent_anchors(changes):
    for who, values in changes.items():
        for knot, sign in values:
            matches = tuple(g for g, terms in changes.items()
                            if any(direction == sign and abs(z-knot) < 5.0000001 for z, direction in terms))
            yield who, knot, sign, matches


def check_scores(report, values, groups):
    primary = [v for (_, t), v in values.items() if t == 3 and v[5]]
    complete = len({v[0] for v in primary}) == groups
    changes, errors = [], []
    comparisons = 0
    for year in range(4):
        rows = [v for (_, t), v in values.items() if t == year]
        sections = dict(outside=[v for v in rows if not v[5]])
        if year == 3:
            sections.update(primary=primary, squared=primary, central=[v for v in rows if v[6]])
        else:
            sections.update(in_range=[v for v in rows if v[5]])
        for tag, subset in sections.items():
            scores = report[tag] if year == 3 else report["spatial"][year][tag]
            for who in [*range(groups), None]:
                selected = [row for row in subset if who is None or who == row[0]]
                score = scores[who]
                require(len(selected) == score.n, "inconsistent denominator")
                comparisons += 1
                central_gap = tag == "central" and len({v[0] for v in selected}) < groups
                if not selected or who is None and (not complete or central_gap):
                    require(score.linear is score.selected is score.delta is None, "missing hold")
                    continue
                pred = np.array([row[2:5] for row in selected])
                exponent = 2 if tag == "squared" else 1
                mean = np.mean(abs(pred[:, 1:] - pred[:, :1])**exponent, axis=0)
                diff = mean[1] - mean[0]
                errors.extend(abs(a-float(b)) for a, b in zip((*mean, diff), score[1:], strict=True))
                if tag == "primary":
                    changes.append(diff)
    return complete, changes, comparisons, max(errors)


def verify():
    rng = random.Random(20261227)
    errors = []
    held = points = summary = excluded = outside = partial = 0
    for trial in range(8):
        groups, table, result, gaps = sample(rng, trial)
        excluded += gaps
        expected, terms = independent_fits(table, result["training"], groups)
        held += groups
        seen = set()
        for p in result["predictions"]:
            require((p.area, p.year) not in seen, "duplicate prediction")
            seen.add((p.area, p.year))
            g, x, y, r, s, keep, central = expected[p.area, p.year]
            require((g, x, y, keep, central) == (p.jurisdiction, float(p.access), float(p.truth),
                                                 p.in_range, p.central), "wrong test set")
            errors.extend((abs(r-float(p.linear)), abs(s-float(p.selected))))
            points += 1
            outside += int(not keep)
        require(seen == set(expected), "incomplete predictions")
        complete, changes, count, error = check_scores(result["scores"], expected, groups)
        errors.append(error)
        partial += int(not complete)
        summary += count
        anchors = list(independent_anchors(terms))
        observed = [(a.group, round(float(a.knot), 7), a.sign, a.supporting) for a in result["anchors"]]
        require(anchors == observed, "anchor mismatch")
        stable = None if not complete else bool(
            changes[-1] < 0 and sum(d < 0 for d in changes[:-1]) > groups/2
            and any(len(hits) >= .75*groups for *_, hits in anchors))
        require(stable is result["stable"], "stability mismatch")
    require((held, points, summary, excluded, outside, partial) == (47, 1720, 550, 38, 63, 1),
            "wrong coverage inventory")
    require(np.all(np.isfinite(errors)) and max(errors) < 1e-7, "outer estimate mismatch")
    return dict(synthetic=True, outer_fits=held, predictions=points, comparisons=summary,
                exclusions=excluded, extrapolations=outside, national_holds=partial,
                max_absolute_error=float(max(errors)), empirical_admission=False)


if __name__ == "__main__":
    print(json.dumps(verify(), allow_nan=False, sort_keys=True))
