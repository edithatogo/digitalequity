# SPDX-License-Identifier: Apache-2.0
"""Study 05 clock and paired service availability on a closed invented network."""
from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction
from hashlib import sha256
import json
from itertools import pairwise
from typing import NamedTuple
from pathlib import Path

from frontier import percolation_robust_voi as cascade
from tools.outage_validation import duration_partition

PROTOCOL = (Path(__file__).resolve().parents[1] / "conductor/verification" /
            "continuation-20261218/hazards/jasper/protocol.json")
LENGTH = 6 * 86400


def windows():
    raw = PROTOCOL.read_bytes()
    if sha256(raw).hexdigest() != "18bd90fc69eeea9c568fb6ff674e16d883bf3e4db5a1c9fba70afe30f55dbf5e":
        raise ValueError("study dates changed")
    calendar = json.loads(raw)
    local = timezone(timedelta(hours=10))

    def convert(field):
        start, end = map(date.fromisoformat, calendar[field])
        limits = start, end + timedelta(days=1)
        if (limits[1] - start).total_seconds() != LENGTH:
            raise ValueError("unknown time support")
        return tuple(datetime.combine(d, time.min, local).astimezone(timezone.utc).isoformat()
                     for d in limits)
    return dict(event=convert("event_local_inclusive"), context=convert("comparison_local_inclusive"))


def _measure(risk, outages):
    """Count the union within the sorted, disjoint at-risk intervals, in seconds."""
    if type(risk) not in (list, tuple) or not risk:
        raise ValueError("no at-risk time")
    previous = total = 0
    intervals = [(timedelta(seconds=a), timedelta(seconds=b), "outage") for a, b in outages]
    for period in risk:
        if type(period) not in (list, tuple) or len(period) != 2:
            raise ValueError("missing interval")
        start, stop = period
        if not (type(start) is type(stop) is int and previous <= start < stop <= LENGTH):
            raise ValueError("invalid at-risk time")
        previous = stop
        span = timedelta(seconds=start), timedelta(seconds=stop)
        total += duration_partition(span, intervals)["outage"]
    return total


class Event(NamedTuple):
    code: str
    node: str
    start: int
    earliest: int
    latest: int


PAIRS = "ABCDEF"
REDUNDANT = "AD"
DOMAINS = {"grid", "road", "backhaul", "alternate", "video_clinic", "road_clinic"}


def _network():
    links = []
    for i in PAIRS:
        remote, road = "video:" + i, "visit:" + i
        links.extend([("grid", remote, "power"), ("pack:" + i, remote, "power"),
                      ("backhaul", remote, "link"), ("video_clinic", remote, "clinic"),
                      ("road", road, "road"), ("road_clinic", road, "clinic")])
        if i in REDUNDANT:
            links.append(("alternate", remote, "link"))
    return {node: {} for edge in links for node in edge[:2]}, links


def _failure(nodes, edges, failed):
    return set().union(*cascade._cascade_failure(nodes, edges, failed))


def _trace(risk, events, battery, bound):
    outages = [(e.node, e.start, getattr(e, bound)) for e in events]
    times = {0, LENGTH}
    for name, start, end in outages:
        times.update((start, end))
        if name == "grid":
            times.add(min(end, start + battery))
    nodes, edges = _network()
    down = {i: [] for i in risk}
    joint = {i: [] for i in risk}
    for left, right in pairwise(sorted(times)):
        failed = {n for n, a, b in outages if a <= left < b}
        if any(n == "grid" and a + battery <= left < b for n, a, b in outages):
            failed.update("pack:" + i for i in PAIRS)
        closed = _failure(nodes, edges, failed)
        for i in risk:
            if "video:" + i in closed:
                down[i].append((left, right))
                if "visit:" + i in closed:
                    joint[i].append((left, right))
    return (tuple(_measure(risk[i], down[i]) for i in risk),
            tuple(_measure(risk[i], joint[i]) for i in risk))


def _paired(risk, events, battery):
    if (type(risk) is not dict or not risk or not set(risk) <= set(PAIRS)
            or type(battery) is not int or not 0 <= battery <= LENGTH
            or type(events) not in (list, tuple)):
        raise ValueError("incompatible scenario")
    codes = set()
    for e in events:
        if (type(e) is not Event or type(e.code) is not str or not e.code.strip() or e.code in codes
                or e.code.strip() != e.code or type(e.node) is not str or e.node not in DOMAINS
                or any(type(t) is not int for t in (e.start, e.earliest, e.latest))
                or not 0 <= e.start <= e.earliest <= e.latest <= LENGTH or e.start == e.latest):
            raise ValueError("invalid event or clock")
        codes.add(e.code)
    if sum(e.node == "grid" for e in events) > 1:
        raise ValueError("only one discharge cycle per schedule")
    total = sum(_measure(periods, [(0, LENGTH)]) for periods in risk.values())

    def arm(autonomy):
        lower = _trace(risk, events, autonomy, "earliest")
        upper = _trace(risk, events, autonomy, "latest")
        remote = sum(lower[0]), sum(upper[0])
        joint = sum(lower[1]), sum(upper[1])
        return dict(remote=remote, joint=joint,
                    by_pair=dict(zip(risk, zip(lower[0], upper[0], strict=True), strict=True)),
                    joint_by_pair=dict(zip(risk, zip(lower[1], upper[1], strict=True), strict=True)),
                    joint_share=tuple(Fraction(x, total) for x in joint))

    base, backup = arm(0), arm(battery)
    lo, hi = base["remote"]
    new_lo, new_hi = backup["remote"]
    delta = new_lo - hi, new_hi - lo
    return dict(risk_seconds=total, base=base, backup=backup,
                minutes_per_pair=tuple(Fraction(x, 60 * len(risk)) for x in delta))


def _design():
    import random

    # The same six pairs and service windows apply to every comparison.
    risk = {i: tuple((day * 86400 + 8 * 3600, day * 86400 + (15 + j) * 3600)
                     for day in range(6)) for j, i in enumerate(PAIRS)}
    rng = random.Random(20261205)
    scenarios = []
    for number in range(16):
        origin = (number % 6) * 86400 + 8 * 3600 + rng.randrange(1800)
        first = origin + 7200 + rng.randrange(1800)
        last = origin + 21600 + rng.randrange(1800)

        def failure(node, end):
            return Event(node, node, origin, end, end + 301)

        power = failure("grid", first)
        road = failure("road", last)
        link = failure("backhaul", origin + 10800 + rng.randrange(1800))
        # An unresolved video endpoint after the last infrastructure repair.
        gap = Event("gap", "video_clinic", last + 350, last + 350, last + 481)
        scenarios.append({"intact": [], "grid": [power], "road": [road], "backhaul": [link],
                          "grid_first": [power, road, link, gap],
                          "road_first": [failure("grid", last), failure("road", first), link, gap]})
    return risk, scenarios


def _distribution(trials):
    """Order the draw bounds for each case and autonomy, without pooling endpoints."""
    def bounds(pairs):
        left, right = (sorted(end) for end in zip(*pairs, strict=True))
        return dict(min=(left[0], right[0]), max=(left[-1], right[-1]),
                    median=tuple((end[7] + end[8]) / 2 for end in (left, right)))

    groups = {}
    for row in trials:
        groups.setdefault((row["case"], row["hours"]), []).append(row)
    report = []
    for (name, hours), rows in groups.items():
        if len(rows) != 16 or {r["draw"] for r in rows} != set(range(16)):
            raise ValueError("incomplete matched draw set")

        def minutes(arm):
            return bounds(tuple(Fraction(v, 60 * len(r[arm]["by_pair"])) for v in r[arm]["remote"])
                          for r in rows)

        report.append(dict(case=name, hours=hours, draws=len(rows), base=minutes("base"),
                           backup=minutes("backup"), change=bounds(r["minutes_per_pair"] for r in rows)))
    return report


def run():
    calendar = windows()
    risk, scenarios = _design()
    capacities = (1, 4, 8)
    raw = json.dumps((calendar, risk, scenarios, capacities, _network()),
                     sort_keys=True, separators=(",", ":")).encode()
    digest = sha256(raw).hexdigest()
    if digest != "3a8d54c46f661924638059bdccc152ab236ec6f5ed3ac7cc57d890fdf6ab9436":
        raise ValueError("fixed scenario changed")
    trials = [dict(draw=number, case=name, hours=hours, **_paired(risk, events, hours * 3600))
              for number, cases in enumerate(scenarios)
              for name, events in cases.items() for hours in capacities]
    return dict(slice_id=cascade.SLICE_ID, geography=cascade.GEOGRAPHY, synthetic=True,
                epistemic_class=cascade.EPISTEMIC_CLASS, track_11_causal_status=cascade.TRACK_11_STATUS,
                track_11_economic_status=cascade.TRACK_11_STATUS, public_promotion_hold=True,
                publication_authorised=False, calibration_accepted=False, care_approval=False,
                economic_model_accepted=False, empirical_design_accepted=False,
                empirical_admission=False, causal_effect=None, icer=None, qaly_gain=None,
                seed=20261205, emails_sent=0, service="video consultation", pairs=len(risk), redundant=tuple(REDUNDANT),
                risk=risk, scenarios=scenarios, windows=calendar, design_sha256=digest, comparisons=trials,
                distribution=_distribution(trials))
