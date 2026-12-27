# SPDX-License-Identifier: Apache-2.0
"""Study 06 support checks on a closed, invented Australian example."""
from collections import Counter
from datetime import date
from fractions import Fraction
from hashlib import sha256
import json
from statistics import mean
from typing import NamedTuple

BASELINE = "2023-08-31"
DAYS = ("2023-09-15", "2023-10-15", "2023-11-15", "2024-11-15", "2024-12-15")
LOCKED = Fraction(69, 320), Fraction(191, 320)
NATIONAL = tuple(range(68))
REGION = (0, 8, 10, 24, 38, 53, 54, 57, 64, 67)


class Area(NamedTuple):
    uid: int
    residents: int | None
    dependent: int
    unresolved: int
    anticipation: str | None
    completion: str | None
    loss: bool


class Month(NamedTuple):
    uid: int
    day: str
    residents: int | None
    video: int | str
    phone: int | str


def _areas():
    for uid in NATIONAL:
        n, known, unknown = {
            64: (100, 25, 25), 65: (80, 0, 80), 66: (0, 0, 0), 67: (None, 0, 0)
        }.get(uid, (80, uid, 0))
        starts = {1: "2023-08-30", 2: None}.get(uid, "2023-12-01")
        ends = "2024-11-01" if uid == 62 else "2024-10-31"
        yield Area(uid, n, known, unknown, starts, ends, uid % 3 == 1)


def _baseline_reason(area):
    """The first local anticipation or change must postdate the baseline."""
    if not area.anticipation or not area.completion:
        return "unknown_timing"
    first = date.fromisoformat(area.anticipation)
    last = date.fromisoformat(area.completion)
    if min(first, last) <= date.fromisoformat(BASELINE):
        return "early_timing"
    if last < first:
        return "unknown_timing"
    return None


def _bounds(area):
    total, known, unknown = area.residents, area.dependent, area.unresolved
    if any(type(n) is not int or n < 0 for n in (known, unknown)):
        raise ValueError("invalid origin support")
    if total is None:
        return None
    if type(total) is not int or total < known + unknown:
        raise ValueError("inconsistent population")
    if not total or _baseline_reason(area):
        return None
    return Fraction(known, total), Fraction(known + unknown, total)


def _cuts(bounds):
    complete = sorted(pair[0] for pair in bounds if pair and pair[0] == pair[1])
    if not complete:
        return None

    def quartile(k):
        # Type 7, zero-based position (n - 1) * k / 4.
        i, r = divmod((len(complete) - 1) * k, 4)
        return complete[i] + (complete[i + 1] - complete[i]) * r / 4 if r else complete[i]

    low, high = quartile(1), quartile(3)
    return (low, high) if low < high else None


def _group(pair, cuts):
    if not pair or pair[0] != pair[1] or not cuts:
        return None
    return "low" if pair[0] <= cuts[0] else "high" if pair[0] >= cuts[1] else "middle"


# Shared assignment or failure links are fixed before inspecting the outcomes.
SHARED = ((4, 5), (5, 6), (55, 56), (12, 52))
NEIGHBOURS = {
    "main": (),
    "boundary": ((7, 48), (49, 8)),
    "coverage": ((7, 48), (49, 8), (9, 54)),
}


def _months():
    for uid in NATIONAL:
        for t, day in enumerate(DAYS):
            total = None if (uid, t) == (60, 1) else 1000 + 5 * (uid % 5 + t)
            video = (uid * 3 + 2 * t + (t >= 3) * (uid % 7)) % 19
            phone = (uid + t * t + (t >= 3) * (uid % 3)) % 13
            yield Month(uid, day, total,
                        {(3, 2): "suppressed", (51, 3): "missing"}.get((uid, t), video),
                        {(11, 0): "missing", (50, 4): "not_applicable",
                         (53, 1): "suppressed"}.get((uid, t), phone))


def _eligible(area):
    if not area.anticipation or not area.completion:
        return False
    first = date.fromisoformat(area.anticipation)
    last = date.fromisoformat(area.completion)
    return date(2023, 12, 1) <= first <= last < date(2024, 11, 1)


def _labels(ids, edges):
    """Keep links through excluded areas. Only retained extremes count below."""
    labels = {uid: uid for uid in ids}
    for i, j in edges:
        left, right = labels[i], labels[j]
        if left != right:
            for uid in labels:
                if labels[uid] == right:
                    labels[uid] = left
    return labels


def _components(arms, labels):
    low, high = ({labels[i] for i in arm} for arm in arms)
    return len(low - high), len(high - low), len(low & high)


def _supported(counts):
    low, high, mixed = counts
    return low >= 5 and high >= 5 and low + high + mixed >= 20


def _reason(area, rows, item):
    if not _eligible(area):
        return "timing"
    if tuple(row.day for row in rows) != DAYS:
        return "month"
    for row in rows:
        if type(row.residents) is not int or row.residents <= 0:
            return "denominator"
        count = getattr(row, item)
        if count in ("suppressed", "missing", "not_applicable"):
            return count
        if type(count) is not int or count < 0:
            raise ValueError("invalid count")
    return None


def _change(rows, item):
    rates = [Fraction(1000 * getattr(row, item), row.residents) for row in rows]
    return mean(rates[3:]) - mean(rates[:3])


def _compare(ids, groups, areas, panel, labels, item, edges):
    # Test exposure adjacency using the full frozen classification, even if
    # one of the neighbours is missing an outcome or lies outside the region.
    neighbours = {i for a, b in edges for i, j in ((a, b), (b, a)) if groups[j] == "high"}
    exclusions = Counter()
    active = {"low": [], "high": []}
    for uid in ids:
        group = groups[uid]
        if group not in active:
            exclusions[group or _baseline_reason(areas[uid]) or "incomplete"] += 1
        elif group == "low" and uid in neighbours:
            exclusions["adjacent"] += 1
        elif reason := _reason(areas[uid], panel[uid], item):
            exclusions[reason] += 1
        else:
            active[group].append(uid)
    low, high = active["low"], active["high"]
    components = _components((low, high), labels)
    contrast = None
    if _supported(components):
        def change(arm):
            return mean(_change(panel[uid], item) for uid in arm)
        contrast = change(high) - change(low)
    return dict(components=components, areas=(len(low), len(high)), excluded=dict(exclusions),
                low_loss=sum(areas[uid].loss for uid in low),
                high_loss=sum(areas[uid].loss for uid in high), contrast=contrast)


def _screen(ids, groups, areas, panel, labels):
    return {item: {case: _compare(ids, groups, areas, panel, labels, item, edges)
                   for case, edges in NEIGHBOURS.items()} for item in ("video", "phone")}


def _verify(values, expected):
    raw = json.dumps(values, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("fixed synthetic frame changed")


def run():
    areas = tuple(_areas())
    _verify((BASELINE, DAYS, LOCKED[0].as_integer_ratio(), LOCKED[1].as_integer_ratio(),
             NATIONAL, REGION, SHARED, NEIGHBOURS, areas),
            "36d927dcc23656c4e5133b0da309182cbc8473990e81f8da0bacd453f76e05e1")
    bounds = tuple(map(_bounds, areas))
    groups = tuple(_group(pair, LOCKED) for pair in bounds)
    cuts = _cuts(bounds)
    national = tuple(_group(pair, cuts) for pair in bounds)
    if not cuts or cuts != LOCKED or groups != national:
        raise ValueError("national cut mismatch")
    baseline = dict(resolved=0, interval=0, zero=0, missing=0, early_timing=0, unknown_timing=0,
                    timing_population=0, resolved_population=0, interval_population=0)
    for area, pair in zip(areas, bounds, strict=True):
        if not area.residents:
            baseline["missing" if area.residents is None else "zero"] += 1
        elif pair is None:
            baseline[_baseline_reason(area)] += 1
            baseline["timing_population"] += area.residents
        else:
            key = "resolved" if pair[0] == pair[1] else "interval"
            baseline[key] += 1
            baseline[key + "_population"] += area.residents
    labels = _labels(NATIONAL, SHARED)
    months = tuple(_months())
    _verify(months, "83061e99f51efa40379a0e3a6c547c8221cc5b4385fe7e6f44ecf2cc03153ad8")
    panel = {uid: [] for uid in NATIONAL}
    for row in months:
        panel[row.uid].append(row)
    return dict(slice_id="TRACK-23-PR-2", geography="Australia", synthetic=True,
                epistemic_class="modelled_scenario", public_promotion_hold=True,
                identification="not_estimable", track_11_causal_status="not_estimable",
                track_11_economic_status="not_estimable", causal_effect=None, icer=None,
                qaly_gain=None, economic_model_accepted=False, empirical_design_accepted=False,
                empirical_admission=False, care_approval=False, publication_authorised=False, emails_sent=0,
                cuts=cuts, bounds=bounds, bounds_epistemic_class="partial_id_bound", baseline=baseline,
                classified=dict(Counter(g for g in groups if g)),
                regional=_screen(REGION, groups, areas, panel, labels),
                national=_screen(NATIONAL, national, areas, panel, labels))
