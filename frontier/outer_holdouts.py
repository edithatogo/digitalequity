# SPDX-License-Identifier: Apache-2.0
"""Test Study 04 spatial and temporal holdouts on invented areas only."""
from fractions import Fraction as F
from typing import NamedTuple

from frontier import grouped_hinges as group


class Area(NamedTuple):
    number: int
    jurisdiction: int
    below: int | None
    scored: int | None
    unscored: int | None
    residual: int | None

    @property
    def share(self):
        return F(self.below, self.scored) if self.scored else None


class Cell(NamedTuple):
    number: int
    start: int
    access: int | F | None
    outcome: int | F | None
    compatible: bool = True


class Count(NamedTuple):
    jurisdiction: int
    start: int
    total: int
    eligible: int
    balanced: int


class Frame(NamedTuple):
    years: tuple
    areas: tuple
    observations: tuple
    coverage: tuple
    exclusions: tuple
    rows: tuple


def _latest(releases):
    years = tuple(releases)
    if any(type(y) is not int or y <= 0 for y in years) or len(set(years)) != len(years):
        raise ValueError("invalid release calendar")
    for last in sorted(years, reverse=True):
        window = tuple(range(last - 3, last + 1))
        if set(window).issubset(years):
            return window
    raise ValueError("no four consecutive compatible releases")


def _reasons(area, cell):
    reasons = [] if area.share is not None else ["context"]
    if cell is None:
        return (*reasons, "missing")
    if not cell.compatible:
        reasons.append("definition")
    if cell.access is None:
        reasons.append("access")
    if cell.outcome is None:
        reasons.append("outcome")
    return tuple(reasons)


def freeze(releases, areas, cells):
    """Lock the calendar and count all eligible area-years before looking at errors."""
    years = _latest(releases)
    roster, lookup = {}, {}
    for a in areas:
        if (type(a) is not Area or any(type(n) is not int or n < 0 for n in a[:2])
                or a.number in roster or (a[2:] != (None,) * 4 and (
                    any(type(n) is not int for n in a[2:]) or not 0 <= a.below <= a.scored or a.unscored < 0))):
            raise ValueError("inconsistent area roster or context")
        roster[a.number] = a
    if not roster:
        raise ValueError("empty roster")
    for c in cells:
        if (type(c) is not Cell or any(type(n) is not int for n in c[:2])
                or c.number not in roster or c.start not in years or c[:2] in lookup
                or type(c.compatible) is not bool
                or c.access is not None and (type(c.access) not in (int, F) or not 0 <= c.access <= 100)
                or c.outcome is not None and (type(c.outcome) not in (int, F) or c.outcome < 0)):
            raise ValueError("unsupported or repeated area-year")
        lookup[c[:2]] = c
    areas = tuple(sorted(roster.values()))
    excluded, rows, counts = [], [], {}
    for a in areas:
        panel = [lookup.get((a.number, y)) for y in years]
        failures = [_reasons(a, c) for c in panel]
        for t, (y, c, reason) in enumerate(zip(years, panel, failures, strict=True)):
            tally = counts.setdefault((a.jurisdiction, y), [0, 0, 0])
            tally[0] += 1
            if reason:
                excluded.append((a.number, y, reason))
            else:
                tally[1] += 1
                if not any(failures):
                    tally[2] += 1
                    rows.append(group.Row(a.number, a.jurisdiction, t, c.access, a.share, c.outcome))
    coverage = tuple(Count(*k, *v) for k, v in sorted(counts.items()))
    return Frame(years, areas, tuple(sorted(lookup.values())), coverage, tuple(excluded), tuple(rows))


class Anchor(NamedTuple):
    group: int
    knot: F
    sign: int
    supporting: tuple


def _anchors(models):
    changes = {g: tuple((k, 1 if b > 0 else -1)
                        for k, b in zip(m.knots, m.coef[4:], strict=True) if b)
               for g, m in sorted(models.items())}
    result = []
    for g, knots in changes.items():
        for k, sign in knots:
            hits = tuple(h for h, other in changes.items()
                         if any(s == sign and abs(x - k) <= 5 for x, s in other))
            result.append(Anchor(g, k, sign, hits))
    return tuple(result)


def _stable(models, anchors, pooled, deltas):
    n = len(models)
    if not n or len(deltas) != n or pooled is None or None in deltas:
        return None
    return (pooled < 0 and 2 * sum(d < 0 for d in deltas) > n
            and any(4 * len(a.supporting) >= 3 * n for a in anchors))


class Prediction(NamedTuple):
    area: int
    jurisdiction: int
    year: int
    access: F
    truth: F
    linear: F
    selected: F
    in_range: bool
    central: bool


class Loss(NamedTuple):
    n: int
    linear: F | None
    selected: F | None
    delta: F | None


def _scores(points, groups):
    """Each comparison uses one year and one prediction pair per area."""
    def loss(rows, power):
        if not rows:
            return Loss(0, None, None, None)
        linear = sum(F(abs(p.linear - p.truth))**power for p in rows) / len(rows)
        selected = sum(F(abs(p.selected - p.truth))**power for p in rows) / len(rows)
        return Loss(len(rows), linear, selected, selected - linear)

    def by_group(rows, power=1, complete=False):
        scores = {g: loss([p for p in rows if p.jurisdiction == g], power) for g in groups}
        if complete and any(v.n == 0 for v in scores.values()):
            scores[None] = Loss(len(rows), None, None, None)
        else:
            scores[None] = loss(rows, power)
        return scores

    test = [p for p in points if p.year == 3]
    primary = [p for p in test if p.in_range]
    spatial = {t: dict(in_range=by_group([p for p in points if p.year == t and p.in_range]),
                       outside=by_group([p for p in points if p.year == t and not p.in_range]))
               for t in range(3)}
    return dict(primary=by_group(primary, complete=True), squared=by_group(primary, 2, complete=True),
                central=by_group([p for p in test if p.central], complete=True),
                outside=by_group([p for p in test if not p.in_range]), spatial=spatial)


def _archive(train, test, provider=None):
    report = group.select(train)
    ordered = tuple((r.area, r.year) for r in train)
    deciles = tuple(group._deciles(train))
    report.update(keys=ordered, span=(min(r.access for r in train), max(r.access for r in train)),
                  central=(deciles[0], deciles[-1]))
    # Export after selection. A predictor check cannot alter any choice.
    # Keep outcomes out of the portable evaluation.
    def exports(fits, support):
        predictors = [r._replace(outcome=None) for r in support]
        return {k: group.export(fit, predictors, **(provider or {})) for k, fit in fits.items() if fit is not None}

    report["exports"] = exports(report["full"], train + test)
    for held, fold in report["folds"].items():
        fold["keys"] = tuple((r.area, r.year) for r in train if r.group != held)
        fold["exports"] = exports(fold["fits"], train)
    return report


def _withhold_pooled(scores):
    # One missing primary jurisdiction withholds every pooled contrast.
    for group in scores.values():
        if None in group:
            group[None] = Loss(group[None].n, None, None, None)
        else:
            _withhold_pooled(group)


def compare(releases, areas, cells, *, locked, provider_root=None, provider_python=None,
            provider_binary_sha256=None):
    """Compare held-out years and jurisdictions on exactly the frozen rows."""
    frame = freeze(releases, areas, cells)
    if type(locked) is not Frame or locked != frame:
        raise ValueError("the eligibility record changed")
    groups = sorted({a.jurisdiction for a in frame.areas})
    if len(groups) < 5 or set(groups) != {r.group for r in frame.rows}:
        raise ValueError("at least five complete jurisdictions required")
    reports, selected, points = {}, {}, []
    provider = dict(provider_root=provider_root, provider_python=provider_python,
                    provider_binary_sha256=provider_binary_sha256)
    for held in groups:
        train = [r for r in frame.rows if r.year < 3 and r.group != held]
        test = [r for r in frame.rows if r.group == held]
        report = reports[held] = _archive(train, test, provider)
        linear = report["full"][()]
        model = selected[held] = report["full"][report["winner"]]
        left, right = report["span"]
        low, high = report["central"]
        for r in test:
            points.append(Prediction(r.area, held, r.year, F(r.access), F(r.outcome),
                                     linear.predict(r), model.predict(r), left <= r.access <= right,
                                     low <= r.access <= high))

    scores = _scores(points, groups)
    primary = scores["primary"]
    if primary[None].delta is None:
        _withhold_pooled(scores)
    anchors = _anchors(selected)
    stable = _stable(selected, anchors, primary[None].delta, [primary[g].delta for g in groups])
    return dict(synthetic=True, epistemic_class="modelled_scenario", geography="Australia",
                public_promotion_hold=True, publication_authorised=False, care_approval=False,
                empirical_admission=False, causal_threshold=False, track_11_causal_status="not_estimable",
                track_11_economic_status="not_estimable", emails_sent=0, training=reports,
                anchors=anchors, stable=stable, predictions=tuple(points), scores=scores)
