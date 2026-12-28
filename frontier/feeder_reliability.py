# SPDX-License-Identifier: Apache-2.0
"""Customer-weighted annual bounds for invented, complete feeder summaries only."""
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
import re


@dataclass(frozen=True)
class Basis:
    evidence: str
    operator: str
    vintage: str
    start: date
    end: date                    # exclusive
    coverage: str
    denominator: str
    duration_unit: str
    rounding: str


SYNTHETIC = Basis("invented", "test-grid", "fixed-2023", date(2023, 7, 1), date(2024, 7, 1),
                  "whole_intervals", "fixed_disjoint_customers", "minutes", "hundredths_half_up")


@dataclass(frozen=True)
class Feeder:
    basis: Basis
    name: str
    customers: int
    saidi: str | None
    saifi: str | None
    status: str = "observed"
    protected: bool = False


@dataclass(frozen=True)
class AnnualBounds:
    basis: Basis
    customers: int
    minutes: tuple[int, int]
    interruptions: tuple[int, int]
    public_promotion_hold: bool = field(default=True, init=False)
    empirical_admission: bool = field(default=False, init=False)
    event_window_minutes: None = field(default=None, init=False)

    @property
    def saidi(self):
        return tuple(Fraction(x, self.customers) for x in self.minutes)

    @property
    def saifi(self):
        return tuple(Fraction(x, self.customers) for x in self.interruptions)


def _positive(n):
    return type(n) is int and n > 0


def _totals(customers, text):
    if type(text) is not str or not re.fullmatch(r"(0|[1-9][0-9]*)\.[0-9]{2}", text):
        raise ValueError("expected a nonnegative decimal with two places")
    k = int(text.replace(".", ""))
    # Round half up. Include the lower midpoint and exclude the upper.
    lower = ((2 * k - 1) * customers + 199) // 200
    upper = ((2 * k + 1) * customers - 1) // 200
    return max(0, lower), upper


def compatible(customers, saidi, saifi, period_minutes):
    """Coordinate extrema under whole-minute accounting. No event calendar is fitted."""
    if not _positive(customers) or not _positive(period_minutes):
        raise ValueError("positive integer denominator and observation length required")
    m, top_m = _totals(customers, saidi)
    i, top_i = _totals(customers, saifi)
    # For M customer-minutes and I customer interruptions each
    # interruption lasts at least one minute and at most one period.
    # The customers together cannot lose more than the whole period.
    top_m = min(top_m, period_minutes * min(top_i, customers))
    i = max(i, (m + period_minutes - 1) // period_minutes)
    m, top_i = max(m, i), min(top_i, top_m)
    if i > top_i or m > top_m:
        return None
    return m, top_m, i, top_i


def _feeder_totals(basis, expected, rows):
    """Require the complete declared partition before examining any rates."""
    if type(basis) is not Basis or basis != SYNTHETIC:
        raise ValueError("only the invented annual reporting rule is supported")
    if (type(expected) is not dict or not expected
            or any(type(k) is not str or not k or k != k.strip() or not _positive(n)
                   for k, n in expected.items())):
        raise ValueError("missing or invalid feeder frame")
    expected = expected.copy()
    rows = tuple(rows)
    seen, held = set(), False
    for row in rows:
        if (type(row) is not Feeder or type(row.basis) is not Basis or row.basis != basis
                or type(row.name) is not str or row.name not in expected or row.name in seen
                or not _positive(row.customers) or row.customers != expected[row.name]
                or type(row.protected) is not bool or type(row.status) is not str
                or row.status not in {"observed", "estimated", "withheld", "suppressed", "unknown",
                                      "unlicensed", "not_applicable"}):
            raise ValueError("invalid or incompatible feeder support")
        seen.add(row.name)
        held |= row.protected or row.status != "observed"
    if held or seen != set(expected):
        return None
    minutes = (basis.end - basis.start).days * 1440
    feeders = []
    for row in rows:
        bounds = compatible(row.customers, row.saidi, row.saifi, minutes)
        if bounds is None:
            raise ValueError("no compatible integer totals")
        feeders.append((row.customers, bounds))
    return minutes, feeders


def summarise(basis, expected, rows):
    """Annual projections for the complete partition, before any window choice."""
    checked = _feeder_totals(basis, expected, rows)
    if checked is None:
        return None
    _, feeders = checked
    sums = [0, 0, 0, 0]
    for _, bounds in feeders:
        sums = [a + b for a, b in zip(sums, bounds, strict=True)]
    lo, hi, first, last = sums
    return AnnualBounds(basis, sum(n for n, _ in feeders), (lo, hi), (first, last))


@dataclass(frozen=True)
class WindowBounds:
    basis: Basis
    start: int
    stop: int
    customers: int
    possible_customer_minutes: tuple[int, int]
    epistemic_class: str = field(default="modelled_scenario", init=False)
    public_promotion_hold: bool = field(default=True, init=False)
    empirical_admission: bool = field(default=False, init=False)
    observed_event_minutes: None = field(default=None, init=False)


def _window_extrema(customers, totals, length, start, stop):
    """Sharp limits under the adjacent, non-overlapping interruption rule."""
    least, most, _, events = totals
    active = min(customers, events)
    shorter, longer = sorted((start, length - stop))
    width = stop - start

    # One episode per active customer can cover the longer outer part.
    # Covering both parts also needs a second episode or a full window.
    low, high = 0, min(most, width * active)
    maximum = high
    while low < high:
        budget = (low + high) // 2
        both = min(active, events - active + budget // width)
        capacity = longer * active + shorter * both + budget
        if capacity >= least:
            high = budget
        else:
            low = budget + 1
    return low, maximum


def event_window_bounds(basis, expected, rows, *, start, stop):
    """Minute offsets in [start, stop) relative to the invented year's start."""
    checked = _feeder_totals(basis, expected, rows)
    if checked is None:
        return None
    length, feeders = checked
    if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= length:
        raise ValueError("expected a nonempty whole-minute window inside the reporting year")
    low = high = 0
    for customers, totals in feeders:
        first, last = _window_extrema(customers, totals, length, start, stop)
        low += first
        high += last
    return WindowBounds(basis, start, stop, sum(n for n, _ in feeders), (low, high))
